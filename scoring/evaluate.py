"""Illustrative practice scores only, not validated assessment of employability."""
import re
from .embeddings import encode
from .similarity import best_similarity

# Default similarity range used when a rubric does not set its own.
# Similarity at or below FLOOR earns 0 points; at or above CEILING earns full points.
DEFAULT_FLOOR = 0.15
DEFAULT_CEILING = 0.55


def chunks(text, window=2):
    """Split into single sentences plus overlapping runs of `window` sentences.

    Short chunks keep one idea each (a result sentence is not diluted by the
    action sentences around it), and the overlapping pairs still catch ideas
    that span two sentences.
    """
    sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', text.strip()) if s.strip()]
    if not sentences:
        return []
    result = list(sentences)
    for size in range(2, window + 1):
        for i in range(len(sentences) - size + 1):
            result.append(' '.join(sentences[i:i + size]))
    return result


def evaluate(transcript, rubric):
    if not transcript.strip():
        return {'score':None,'criteria':[],'feedback':['No clear speech was transcribed. Try recording again or correct the transcript.'],'status':'insufficient_audio'}
    parts = chunks(transcript)
    floor = rubric.get('floor', DEFAULT_FLOOR)
    ceiling = rubric.get('ceiling', DEFAULT_CEILING)
    results=[]
    for criterion in rubric['criteria']:
        sim=best_similarity(parts, criterion['references'], encode)
        # Demo mapping only. Calibrate using human-rated examples before real deployment.
        coverage=max(0.0,min(1.0,(sim-floor)/(ceiling-floor)))
        points=round(criterion['weight']*coverage)
        results.append({'id':criterion['id'],'label':criterion['label'],'points':points,'max_points':criterion['weight'],'similarity':round(sim,3),'tip':criterion['tip']})
    # Only give tips for criteria that lost points.
    weak=[x for x in sorted(results,key=lambda r:r['points']/r['max_points']) if x['points']<x['max_points']][:2]
    feedback=[x['tip'] for x in weak] or ['Nice work. Your answer covered every part of the rubric.']
    return {'score':sum(x['points'] for x in results),'criteria':results,'feedback':feedback,'status':'experimental'}