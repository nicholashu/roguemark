import unittest
from experiment_metrics import summarize_timing

class TimingTests(unittest.TestCase):
    def test_weighted_rate_and_elapsed_time_use_recorded_durations(self):
        calls=[{'startedAt':'2026-12-12T00:00:00+00:00','seconds':1,'usage':{'output':100}}, {'startedAt':'2026-12-12T00:00:02+00:00','seconds':9,'usage':{'output':90}}]
        m=summarize_timing(calls,5)
        self.assertEqual(m['averageOutputTokensPerSecond'],19)
        self.assertEqual((m['elapsedSeconds'],m['averageSecondsPerTurn'],m['averageSecondsPerCall']),(11,2.2,5))
    def test_unknown_usage_does_not_become_zero_or_a_complete_average(self):
        m=summarize_timing([{'seconds':1,'usage':{'output':100}},{'seconds':9}],2)
        self.assertIsNone(m['averageOutputTokensPerSecond'])
        self.assertEqual((m['tokenRateCoverage'],m['observedOutputTokensPerSecond']),(0.5,100))
    def test_zero_turns_and_no_calls_have_no_invented_rates(self):
        m=summarize_timing([],0)
        self.assertEqual((m['elapsedSeconds'],m['averageSecondsPerTurn'],m['averageSecondsPerCall'],m['averageOutputTokensPerSecond']),(None,None,None,None))

if __name__=='__main__':unittest.main()
