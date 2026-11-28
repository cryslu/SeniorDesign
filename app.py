from pathlib import Path
import io
import json
import wave
import subprocess
import tempfile
from functools import lru_cache
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import numpy as np
from pydantic import BaseModel
from scoring.evaluate import evaluate
from scoring.feedback import summary
ROOT=Path(__file__).resolve().parent
QUESTIONS=json.loads((ROOT/'questions/questions.json').read_text())
RUBRICS=json.loads((ROOT/'rubrics/rubrics.json').read_text())
app=FastAPI(title='Offline Interview Practice')
app.mount('/static',StaticFiles(directory=str(ROOT/'frontend')),name='static')

@app.get('/')
def home(): return FileResponse(ROOT/'frontend/index.html')

@app.get('/questions-list.html')
def questions_list(): return FileResponse(ROOT/'frontend/questions-list.html')

@app.get('/technical-list.html')
def technical_list(): return FileResponse(ROOT/'frontend/technical-list.html')

@app.get('/technical-questions.html')
def technical_questions_page(): return FileResponse(ROOT/'frontend/technical-questions.html')

@app.get('/api/technical-questions')
def technical_questions(): return FileResponse(ROOT/'questions/technical-questions.json', media_type='application/json')

@app.get('/practice.html')
def practice(): return FileResponse(ROOT/'frontend/practice.html')

@app.get('/api/questions')
def questions(): return QUESTIONS

@app.get('/api/questions/{qid}')
def get_question(qid:int):
    q=next((x for x in QUESTIONS if x['id']==qid),None)
    if not q: raise HTTPException(404,'Question not found')
    return q

@app.get('/api/questions/{qid}/audio')
def question_audio(qid:int):
    q=next((x for x in QUESTIONS if x['id']==qid),None)
    if not q: raise HTTPException(404,'Question not found')
    audio=ROOT/'questions'/q['audio_file']
    if not audio.is_file(): raise HTTPException(404,'Question audio not generated; run generate_audio.py')
    return FileResponse(audio,media_type='audio/wav')

class EvaluateRequest(BaseModel):
    question_id:int
    answer:str

@app.post('/api/evaluate')
def score(req:EvaluateRequest):
    q=next((x for x in QUESTIONS if x['id']==req.question_id),None)
    if not q: raise HTTPException(404,'Question not found')
    if len(req.answer)>20000: raise HTTPException(413,'Transcript too long')
    rubric_id=q.get('rubric_id','R_BEHAVIOR')
    if rubric_id not in RUBRICS:
        raise HTTPException(500,f'Rubric {rubric_id} is not configured')
    result=evaluate(req.answer,RUBRICS[rubric_id]); result['summary']=summary(result)
    return result

@lru_cache(maxsize=1)
def get_whisper_model():
    from faster_whisper import WhisperModel
    model_path = ROOT / 'models' / 'whisper-tiny-en'
    if not model_path.is_dir():
        raise HTTPException(503, 'Offline Whisper model missing; run setup_models.py on a connected development computer')
    return WhisperModel(str(model_path), device='cpu', compute_type='int8', local_files_only=True)

@app.post('/api/transcribe')
async def transcribe(audio: UploadFile = File(...)):
    """Transcribe audio (WebM or WAV) locally with CPU-only Whisper."""
    data = await audio.read(12 * 1024 * 1024 + 1)
    if len(data) > 12 * 1024 * 1024:
        raise HTTPException(413, 'Audio too large')
    
    print(f"DEBUG: Received {len(data)} bytes, filename: {audio.filename}, content_type: {audio.content_type}")
    
    # If it's WebM, convert to WAV first
    if audio.filename.endswith('.webm') or audio.content_type == 'audio/webm':
        print("DEBUG: Converting WebM to WAV")
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                tmpdir = Path(tmpdir)
                input_file = tmpdir / 'input.webm'
                output_file = tmpdir / 'output.wav'
                
                # Write WebM data to temp file
                input_file.write_bytes(data)
                print(f"DEBUG: Wrote {len(data)} bytes to input file")
                
                # Convert WebM to 16kHz mono WAV using ffmpeg
                result = subprocess.run(
                    ['ffmpeg', '-i', str(input_file), '-acodec', 'pcm_s16le', '-ar', '16000', '-ac', '1', str(output_file), '-y', '-loglevel', 'error'],
                    capture_output=True,
                    timeout=30
                )
                
                print(f"DEBUG: ffmpeg returncode: {result.returncode}")
                if result.returncode != 0:
                    print(f"DEBUG: ffmpeg stderr: {result.stderr.decode()}")
                    raise HTTPException(400, f'Failed to convert audio format: {result.stderr.decode()}')
                
                data = output_file.read_bytes()
                print(f"DEBUG: Converted audio is {len(data)} bytes")
        except subprocess.TimeoutExpired:
            raise HTTPException(408, 'Audio conversion timeout')
        except HTTPException:
            raise
        except Exception as e:
            print(f"DEBUG: Exception during conversion: {str(e)}")
            raise HTTPException(400, f'Failed to convert audio: {str(e)}')
    
    # Now process as WAV
    print(f"DEBUG: Processing as WAV, data size: {len(data)}")
    try:
        with wave.open(io.BytesIO(data), 'rb') as wf:
            channels = wf.getnchannels()
            sample_width = wf.getsampwidth()
            comp_type = wf.getcomptype()
            framerate = wf.getframerate()
            print(f"DEBUG: WAV info - channels: {channels}, sample_width: {sample_width}, comp_type: {comp_type}, framerate: {framerate}")
            
            if (channels, sample_width, comp_type, framerate) != (1, 2, 'NONE', 16000):
                raise HTTPException(400, f'Expected mono 16-bit PCM WAV at 16kHz, got {channels}ch, {sample_width}B, {comp_type}, {framerate}Hz')
            
            frame_count = wf.getnframes()
            print(f"DEBUG: Frame count: {frame_count}")
            if frame_count > 16000 * 125:
                raise HTTPException(413, 'Recording exceeds the 2-minute limit')
            
            pcm_data = wf.readframes(frame_count)
            print(f"DEBUG: PCM data size: {len(pcm_data)}")
            if len(pcm_data) != frame_count * 2:
                raise HTTPException(400, 'Invalid WAV file')
    except (wave.Error, EOFError) as e:
        print(f"DEBUG: Wave error: {str(e)}")
        raise HTTPException(400, f'Invalid WAV file: {str(e)}')
    except HTTPException:
        raise
    
    if not pcm_data:
        print("DEBUG: No PCM data, returning empty transcript")
        return {'transcript': ''}
    
    print("DEBUG: Running Whisper transcription")
    samples = np.frombuffer(pcm_data, dtype='<i2').astype(np.float32) / 32768.0
    print(f"DEBUG: Samples shape: {samples.shape}, min: {samples.min()}, max: {samples.max()}")
    
    model = get_whisper_model()
    segments, _ = model.transcribe(samples, language='en', beam_size=1, vad_filter=False, condition_on_previous_text=False)
    transcript = ' '.join(segment.text.strip() for segment in segments).strip()
    print(f"DEBUG: Transcript: '{transcript}'")
    return {'transcript': transcript}
