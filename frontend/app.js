// DOM helper function
const $ = (id) => document.getElementById(id);

// Application state
let questions = [];
let selected = null;
let recorder = null;
let stream = null;
let chunks = [];
let remaining = 120;
let interval = null;
let recording = false;

/**
 * Fetches JSON data and throws an error if the response is not ok.
 */
async function jsonFetch(url, opts) {
  const response = await fetch(url, opts);
  if (!response.ok) {
    const detail = await response.text();
    throw Error(detail);
  }
  return response.json();
}

/**
 * Initializes the application by fetching questions and populating the select dropdown.
 */
async function init() {
  questions = await jsonFetch('/api/questions');

  $('question').replaceChildren(
    ...questions.map((q) => new Option(`${q.id}. ${q.category}`, q.id))
  );

  $('question').onchange = updateSelected;

  if (!questions.length) {
    $('question').disabled = true;
    $('status').textContent = 'No questions are available.';
    return;
  }

  updateSelected();
}

/**
 * Updates the selected question and displays its details.
 */
function updateSelected() {
  selected = questions.find((q) => String(q.id) === $('question').value) || null;

  $('questionText').textContent = selected?.question || '';
  $('questionMeta').textContent = selected
    ? `${selected.competency} · ${selected.difficulty}`
    : '';

  const followUps = selected?.follow_ups || [];
  $('followUps').hidden = followUps.length === 0;

  $('followUpList').replaceChildren(
    ...followUps.map((text) => {
      const li = document.createElement('li');
      li.textContent = text;
      return li;
    })
  );

  $('results').hidden = true;
  $('transcript').value = '';
  $('audioStatus').textContent = '';
}

/**
 * Plays the audio for the selected question.
 */
$('play').onclick = () => {
  if (!selected) return;

  const audio = new Audio('/api/questions/' + encodeURIComponent(selected.id) + '/audio');
  audio.play().catch(() => {
    $('audioStatus').textContent =
      'Could not play the question audio. Check that the generated audio file is available.';
  });
};

/**
 * Updates the timer display with current remaining time.
 */
function timerText() {
  $('timer').textContent = `${String(Math.floor(remaining / 60)).padStart(2, '0')}:${String(
    remaining % 60
  ).padStart(2, '0')}`;
}

/**
 * Starts recording user's answer.
 */
$('start').onclick = async () => {
  if (!selected) {
    $('status').textContent = 'Choose a question before recording.';
    return;
  }

  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    chunks = [];

    const context = new AudioContext();
    const source = context.createMediaStreamSource(stream);
    const processor = context.createScriptProcessor(4096, 1, 1);
    const buffers = [];

    processor.onaudioprocess = (e) => {
      if (recording) {
        buffers.push(new Float32Array(e.inputBuffer.getChannelData(0)));
      }
    };

    source.connect(processor);
    processor.connect(context.destination);

    recorder = {
      context,
      source,
      processor,
      buffers,
      rate: context.sampleRate,
    };

    recording = true;
    remaining = 120;
    timerText();

    $('start').disabled = true;
    $('stop').disabled = false;
    $('question').disabled = true;
    $('status').textContent = 'Recording...';

    interval = setInterval(() => {
      remaining--;
      timerText();
      if (remaining <= 0) stopRecording();
    }, 1000);
  } catch (error) {
    $('status').textContent = 'Microphone error: ' + error.message;
  }
};

/**
 * Converts audio samples to WAV format.
 */
function makeWav(samples, sampleRate) {
  const length = Math.floor((samples.length * 16000) / sampleRate);
  const buffer = new ArrayBuffer(44 + length * 2);
  const view = new DataView(buffer);

  function str(pos, s) {
    for (let i = 0; i < s.length; i++) {
      view.setUint8(pos + i, s.charCodeAt(i));
    }
  }

  str(0, 'RIFF');
  view.setUint32(4, 36 + length * 2, true);
  str(8, 'WAVE');

  str(12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, 16000, true);
  view.setUint32(28, 32000, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);

  str(36, 'data');
  view.setUint32(40, length * 2, true);

  for (let i = 0; i < length; i++) {
    const pos = (i * sampleRate) / 16000;
    const lo = Math.floor(pos);
    const hi = Math.min(lo + 1, samples.length - 1);
    const f = pos - lo;
    const v = Math.max(
      -1,
      Math.min(1, (samples[lo] || 0) * (1 - f) + (samples[hi] || 0) * f)
    );

    view.setInt16(44 + i * 2, v < 0 ? v * 32768 : v * 32767, true);
  }

  return new Blob([buffer], { type: 'audio/wav' });
}

/**
 * Stops recording and sends audio for transcription.
 */
async function stopRecording() {
  if (!recording) return;

  recording = false;
  clearInterval(interval);

  $('stop').disabled = true;
  $('status').textContent = 'Transcribing locally...';

  const { context, source, processor, buffers, rate } = recorder;

  processor.disconnect();
  source.disconnect();
  stream.getTracks().forEach((t) => t.stop());
  await context.close();

  const total = buffers.reduce((n, b) => n + b.length, 0);
  const samples = new Float32Array(total);
  let pos = 0;

  for (const b of buffers) {
    samples.set(b, pos);
    pos += b.length;
  }

  const data = new FormData();
  data.append('audio', makeWav(samples, rate), 'answer.wav');

  try {
    const output = await jsonFetch('/api/transcribe', {
      method: 'POST',
      body: data,
    });

    $('transcript').value = output.transcript;
    $('status').textContent = 'Transcription complete. Review the text before scoring.';
  } catch (error) {
    $('status').textContent =
      'Transcription unavailable: ' + error.message + '. You can type the answer manually.';
  } finally {
    $('start').disabled = false;
    $('question').disabled = false;
  }
}

$('stop').onclick = stopRecording;

/**
 * Scores the user's answer.
 */
$('score').onclick = async () => {
  if (recording) {
    $('status').textContent = 'Stop recording first.';
    return;
  }

  if (!selected) {
    $('status').textContent = 'Choose a question before scoring.';
    return;
  }

  try {
    $('status').textContent = 'Evaluating locally...';

    const response = await jsonFetch('/api/evaluate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        question_id: selected.id,
        transcript: $('transcript').value,
      }),
    });

    $('results').hidden = false;
    $('summary').textContent = response.summary;
    $('scoreValue').textContent =
      response.score === null ? 'No score' : `${response.score}/100 (experimental)`;

    $('criteria').replaceChildren(
      ...response.criteria.map((c) => {
        const el = document.createElement('div');
        el.className = 'criterion';

        const label = document.createElement('div');
        label.textContent = `${c.label}: ${c.points}/${c.max_points}`;

        const bar = document.createElement('div');
        bar.className = 'bar';

        const fill = document.createElement('div');
        fill.className = 'fill';
        fill.style.width = (100 * c.points) / c.max_points + '%';

        bar.append(fill);
        el.append(label, bar);

        return el;
      })
    );

    $('tips').replaceChildren(
      ...response.feedback.map((tip) => {
        const li = document.createElement('li');
        li.textContent = tip;
        return li;
      })
    );

    $('status').textContent = 'Feedback ready.';
  } catch (error) {
    $('status').textContent = 'Scoring error: ' + error.message;
  }
};

// Initialize the application when the page loads
init().catch((e) => ($('status').textContent = e.message));

