"""Timing/rate calculations from measured Pi call records; no billing estimates."""
from datetime import datetime

def summarize_timing(calls, turns):
    complete=[c for c in calls if not c.get('pending')]
    timed=[c for c in complete if isinstance(c.get('seconds'),(int,float)) and c['seconds']>=0]
    active=sum(c['seconds'] for c in timed)
    elapsed=None
    if complete and len(timed)==len(complete) and all(c.get('startedAt') for c in complete):
        value=(datetime.fromisoformat(complete[-1]['startedAt'])-datetime.fromisoformat(complete[0]['startedAt'])).total_seconds()+complete[-1]['seconds']
        if value>=0:elapsed=value
    reported=[c for c in timed if isinstance((c.get('usage') or {}).get('output'),(int,float))]
    output=sum(c['usage']['output'] for c in reported)
    reported_seconds=sum(c['seconds'] for c in reported)
    coverage=len(reported)/len(complete) if complete else 0
    return {
        'elapsedSeconds':elapsed,
        'activeCallSeconds':active,
        'averageSecondsPerTurn':elapsed/turns if elapsed is not None and turns>0 else None,
        'averageSecondsPerCall':active/len(timed) if timed else None,
        'reportedOutputTokens':output,
        'averageOutputTokensPerSecond':output/active if coverage==1 and active>0 else None,
        'observedOutputTokensPerSecond':output/reported_seconds if reported_seconds>0 else None,
        'tokenRateCoverage':coverage,
        'timedCalls':len(timed),
        'definition':'Run time: first call timestamp to last call timestamp plus its measured duration. Average seconds/turn uses that elapsed interval. Average seconds/call uses summed measured call time. Weighted output tokens/sec is summed Pi-reported output tokens divided by summed call seconds, including startup/request overhead; it is not pure decode speed. Reasoning tokens are included when the provider includes them in output usage. Incomplete token coverage is never silently treated as zero output.'
    }
