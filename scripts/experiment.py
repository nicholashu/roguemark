"""Experiment 1: real, isolated Pi decisions over the unchanged dungeon engine."""
from __future__ import annotations
import argparse, concurrent.futures, datetime, hashlib, json, pathlib, subprocess, tempfile, threading, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECKPOINT = ROOT / 'results/experiment-1.checkpoint.json'
TURN_CAP = 420
CALL_CAP = 420
MAX_TOKENS = 32768
TIMEOUT = 240
MODELS = [('luna', 'GPT 6 Luna', 'codex/gpt-6-luna'), ('deepseek', 'DeepSeek V4.1 Flash', 'deepseek/deepseek-flash'), ('haiku', 'Haiku 5.5', 'claude/claude-haiku-5-5')]
FLAGS = ['--no-tools', '--no-skills', '--no-context-files', '--no-extensions', '--no-mcp', '--no-prompt-templates', '--no-themes', '--no-session', '--offline']
PROMPT = '''You are playing a turn-based dungeon. Retrieve each floor's relic R, then walk onto stairs > to descend; escape floor 3. Permanent death. You attack by moving toward an adjacent monster, dealing 3 damage. Monsters move when within Manhattan distance 4 and attack when adjacent: goblins deal 2, brutes 4 in this hard game. A potion heals up to 9 HP and consumes a turn; traps ^ deal 3. Items are picked up by walking onto them. You start with 20 HP and 1 potion. Every action consumes a turn, including wait and blocked movement. Directions: 0 north (y-1), 1 east (x+1), 2 south (y+1), 3 west (x-1). Coordinates start at (0,0) top left. Map: ? unknown, # wall, . floor, @ you, g goblin, O brute, + potion, R relic, ^ trap, > stairs. Map includes remembered tiles/items; visibleMonsters contains current visible monsters with HP. Stairs are supplied only once observed. No hidden information is available. Maximize escape, then relics, floor and survival. The engine permits up to 420 turns. Respond with ONLY JSON: {"actions":[{"type":"move","dir":0}]} or heal/wait objects without dir. Choose 1 to 5 explicit actions; each must be legal when executed. Execution stops early on any visible monster, blocked action, terminal state or changed floor. No code, tools, policy or explanation. Keep reasoning concise enough to return an action within the output budget. Each call has this same prompt, current observation and up to 8 recent executed actions/events, with no other conversation context. previousResponseError, when present, reports a validation or provider failure in your last response. That failed response advanced no game turn unless executedTurns explicitly lists partial execution. Correct the reported problem and return an explicit action; never assume unexecuted actions happened.'''
SETTINGS = {'harness': 'Pi CLI', 'api': 'openai-completions', 'thinking': 'low', 'maxTokens': MAX_TOKENS, 'temperature': 'provider default; omitted for all', 'compat': {'supportsStore': True, 'maxTokensField': 'max_tokens'}, 'flags': FLAGS, 'contextPolicy': 'new ephemeral Pi process per call; shared prompt, current fog-of-war observation, last 8 executed actions/events, and feedback on the immediately previous invalid/provider response', 'turnCap': TURN_CAP, 'callCap': CALL_CAP, 'timeoutSeconds': TIMEOUT, 'retry': False, 'invalidResponseStop': 5, 'consecutiveProviderErrorStop': 3}
TERMINAL = {'DEAD', 'ESCAPED', 'TIMEOUT'}
LOCK = threading.RLock()

def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def engine_source():
    path = ROOT / ('baseline.html' if (ROOT / 'baseline.html').exists() else 'index.html')
    return path.read_text().split('<script>')[1].split('</script>')[0]

def parse_pi(stdout, expected_model, expected_provider="omni"):
    messages = []
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get('type') == 'message_end' and event.get('message', {}).get('role') == 'assistant':
            messages.append(event['message'])
    if len(messages) != 1:
        raise ValueError('Expected exactly one assistant message')
    m = messages[0]
    if m.get('model') != expected_model or m.get('provider') != expected_provider:
        raise ValueError('Unexpected Pi model/provider; no action executed')
    if any(part.get('type') == 'toolCall' for part in m.get('content', [])):
        raise ValueError('Unexpected tool request; no action executed')
    return {'piModel': m['model'], 'provider': m['provider'], 'api': m.get('api'), 'stopReason': m.get('stopReason'), 'error': m.get('errorMessage'), 'usage': {k: v for k, v in (m.get('usage') or {}).items() if k != 'cost'}, 'text': ''.join(p.get('text', '') for p in m.get('content', []) if p.get('type') == 'text')}

def parse_actions(text):
    result = json.loads(text)
    if not isinstance(result, dict) or set(result) != {'actions'} or not isinstance(result['actions'], list) or not 1 <= len(result['actions']) <= 5:
        raise ValueError('Expected actions array with 1 to 5 entries')
    for a in result['actions']:
        if not isinstance(a, dict) or a.get('type') not in {'move', 'heal', 'wait'} or set(a) != ({'type', 'dir'} if a['type'] == 'move' else {'type'}):
            raise ValueError('Invalid action object')
        if a['type'] == 'move' and (type(a['dir']) is not int or not 0 <= a['dir'] <= 3):
            raise ValueError('Invalid direction')
    return result['actions']

class Game:
    def __init__(self):
        self.proc = subprocess.Popen(['node', str(ROOT / 'scripts/engine.cjs')], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.observation = self.request()['observation']
    def request(self, action=None):
        self.proc.stdin.write(json.dumps({'action': action}) + '\n')
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError('Game engine exited unexpectedly')
        r = json.loads(line)
        if 'error' in r:
            raise ValueError(r['error'])
        return r
    def step(self, action):
        result = self.request(action)
        self.observation = result['observation']
        return result
    def restore(self, initial, steps):
        if self.observation != initial:
            raise ValueError('Checkpoint initial observation differs from engine')
        for step in steps:
            if self.observation != step['before']:
                raise ValueError('Checkpoint before-state mismatch')
            r = self.step(step['action'])
            if r['observation'] != step['after'] or r['event']['events'] != step['events']:
                raise ValueError('Checkpoint replay mismatch')
    def close(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            self.proc.wait()
        for pipe in [self.proc.stdin, self.proc.stdout]:
            if pipe and not pipe.closed:
                pipe.close()

class Player:
    def __init__(self, ident, name, model, cfg, directory, prior=None):
        self.model = model
        self.provider = cfg.get("provider", "omni")
        self.game = Game()
        self.p = prior or {'id': ident, 'name': name, 'requestedModel': model, 'calls': [], 'steps': [], 'invalidActions': 0, 'errors': [], 'initialObservation': self.game.observation}
        self.recent = []
        self.feedback = None
        self.invalid_streak = 0
        self.provider_streak = 0
        self.fatal = None
        if prior:
            if prior['requestedModel'] != model:
                raise ValueError('Checkpoint model mismatch')
            self.game.restore(prior['initialObservation'], prior['steps'])
            self.recent = [{'turn': s['after']['turn'], 'action': s['action'], 'events': s['events'], 'position': [s['after']['x'], s['after']['y']]} for s in prior['steps']][-8:]
            for c in prior['calls']:
                if c.get('pending'):
                    # A killed/in-flight call is charged to the cap but never silently replayed.
                    c.pop('pending');c['error'] = 'Interrupted Pi call; provider completion and usage unknown'
                    self.p['errors'].append({'call': c['number'], 'error': c['error']})
                if c.get('error'):
                    self.provider_streak += 1
                    self.feedback = {'kind': 'provider', 'message': c['error'], 'executedTurns': c['executedTurns']}
                elif c.get('validationError'):
                    self.provider_streak = 0
                    self.invalid_streak = 0 if c.get('proposedActions') else self.invalid_streak + 1
                    self.feedback = {'kind': 'validation', 'message': c['validationError'], 'executedTurns': c['executedTurns']}
                else:
                    self.invalid_streak = self.provider_streak = 0
                    self.feedback = None
            self.feedback = prior['calls'][-1].get('nextFeedback', self.feedback) if prior['calls'] else None
            self.fatal = prior.get('fatal')
        self.agent = directory / ident / 'agent'
        self.agent.mkdir(parents=True, mode=0o700)
        self.work = directory / ident / 'empty'
        self.work.mkdir()
        m = next(m for m in cfg['models'] if m['id'] == model)
        m = {**m, 'api': 'openai-completions', 'maxTokens': MAX_TOKENS, 'compat': {**m.get('compat', {}), **SETTINGS['compat']}}
        path = self.agent / 'models.json'
        path.write_text(json.dumps({'providers': {self.provider: {'baseUrl': cfg['baseUrl'], 'apiKey': cfg['apiKey'], 'api': 'openai-completions', 'models': [m]}}}))
        path.chmod(0o600)
        (self.agent / 'settings.json').write_text(json.dumps({'retry': {'enabled': False}, 'compaction': {'enabled': False}}))
    @property
    def obs(self):
        return self.game.observation
    def user_input(self):
        user = {'observation': self.obs, 'recent': self.recent[-8:]}
        if self.feedback:
            user['previousResponseError'] = self.feedback
        return user
    def cli(self, user):
        command = ['pi', '--agent-dir', str(self.agent), *FLAGS, '--provider', self.provider, '--model', self.model, '--thinking', 'low', '--system-prompt', PROMPT, '--mode', 'json', '--print', json.dumps(user, separators=(',', ':'))]
        return subprocess.run(command, cwd=self.work, capture_output=True, text=True, timeout=TIMEOUT, env=getattr(self, "env", None))
    def finished(self):
        return self.obs['status'] in TERMINAL or self.obs['turn'] >= TURN_CAP or len(self.p['calls']) >= CALL_CAP or bool(self.fatal)
    def call(self, save=lambda: None, execute=None):
        user = self.user_input()
        entry = {'number': len(self.p['calls']) + 1, 'startedAt': utc(), 'observation': self.obs, 'recent': self.recent[-8:], 'executedTurns': [], 'pending': True}
        for field in ['history', 'phase', 'explorerLog']:
            if field in user:
                entry[field] = user[field]
        if self.feedback:
            entry['previousResponseError'] = self.feedback
        with LOCK:
            self.p['calls'].append(entry)
            save()
        start = time.monotonic()
        try:
            raw = (execute or self.cli)(user)
            answer = parse_pi(raw.stdout, self.model, self.provider)
            with LOCK:
                text = answer.pop('text')
                entry.update(answer)
                entry['processExitCode'] = raw.returncode
                if entry.get('error') or entry.get('stopReason') == 'error':
                    raise RuntimeError(entry.get('error') or 'Pi provider error')
                self.provider_streak = 0
                try:
                    entry['proposedActions'] = parse_actions(text)
                except (ValueError, TypeError) as e:
                    self.p['invalidActions'] += 1
                    self.invalid_streak += 1
                    message = 'Output budget exhausted before a valid action' if entry.get('stopReason') == 'length' else str(e)
                    entry['validationError'] = message
                    self.feedback = {'kind': 'validation', 'message': message + '; return a concise explicit action in the required JSON format', 'executedTurns': []}
                    if self.invalid_streak >= SETTINGS['invalidResponseStop']:
                        self.fatal = 'OUTPUT_BUDGET' if entry.get('stopReason') == 'length' else 'INVALID_RESPONSES'
                    return
                self.invalid_streak = 0
                self.feedback = None
                for action in entry['proposedActions']:
                    if action not in self.obs['legalActions']:
                        self.p['invalidActions'] += 1
                        entry['validationError'] = 'Action illegal in the current observation'
                        self.feedback = {'kind': 'validation', 'message': entry['validationError'] + '; use the current legalActions', 'executedTurns': list(entry['executedTurns'])}
                        break
                    before = self.obs
                    r = self.game.step(action)
                    step = {'call': entry['number'], 'before': before, 'action': action, 'events': r['event']['events'], 'after': self.obs}
                    self.p['steps'].append(step)
                    entry['executedTurns'].append(self.obs['turn'])
                    self.recent.append({'turn': self.obs['turn'], 'action': action, 'events': step['events'], 'position': [self.obs['x'], self.obs['y']]})
                    self.recent = self.recent[-8:]
                    print(f"{self.p['id']} call {entry['number']} turn {self.obs['turn']} floor {self.obs['floor']} HP {self.obs['hp']} relics {self.obs['relics']} {self.obs['status']}", flush=True)
                    if self.obs['status'] in TERMINAL or self.obs['turn'] >= TURN_CAP or self.obs['floor'] != before['floor'] or before['visibleMonsters'] or self.obs['visibleMonsters'] or 'Hit a wall' in step['events']:
                        break
        except Exception as e:
            with LOCK:
                message = f'Pi timed out at {TIMEOUT} seconds' if isinstance(e, subprocess.TimeoutExpired) else str(e)
                entry['error'] = message
                self.p['errors'].append({'call': entry['number'], 'error': message})
                self.provider_streak += 1
                self.feedback = {'kind': 'provider', 'message': message, 'executedTurns': list(entry['executedTurns'])}
                if isinstance(e, ValueError) and ('Unexpected Pi model' in message or 'tool request' in message):
                    self.fatal = 'IDENTITY_ERROR'
                elif self.provider_streak >= SETTINGS['consecutiveProviderErrorStop']:
                    self.fatal = 'PROVIDER_ERROR'
        finally:
            with LOCK:
                entry.pop('pending', None)
                entry['seconds'] = time.monotonic() - start
                entry['nextFeedback'] = self.feedback
                self.p['fatal'] = self.fatal
                self.p['result'] = self.obs
                save()
    def finish(self):
        self.p['result'] = self.obs
        self.p['stopReason'] = self.obs['status'] if self.obs['status'] in TERMINAL else self.fatal or ('TURN_CAP' if self.obs['turn'] >= TURN_CAP else 'CALL_CAP')
        positions = {(1, self.p['initialObservation']['x'], self.p['initialObservation']['y'])}
        repeats = 0
        for step in self.p['steps']:
            a, b = step['before'], step['after']
            pos = (b['floor'], b['x'], b['y'])
            if step['action']['type'] == 'move' and (a['floor'], a['x'], a['y']) != pos:
                repeats += pos in positions
                positions.add(pos)
        self.p['repeatedMoves'] = repeats
        self.game.close()

def main():
    args = argparse.ArgumentParser()
    args.add_argument('--resume', action='store_true')
    options = args.parse_args()
    cfg = json.loads((pathlib.Path.home() / '.pi/agent/models.json').read_text())['providers']['omni']
    req = urllib.request.Request(cfg['baseUrl'] + '/v1/models', headers={'Authorization': 'Bearer ' + cfg['apiKey']})
    catalog = json.load(urllib.request.urlopen(req, timeout=20))['data']
    if any(m not in {x['id'] for x in catalog} for _, _, m in MODELS):
        raise RuntimeError('An exact requested model is absent from the live catalog')
    source_hash = hashlib.sha256(engine_source().encode()).hexdigest()
    if CHECKPOINT.exists() and not options.resume:
        raise RuntimeError('Checkpoint already exists; use --resume rather than silently restart real calls')
    meta = json.loads(CHECKPOINT.read_text()) if options.resume else {'schema': 'dungeon-pi-v1', 'experiment': 1, 'seed': '4172', 'difficulty': 'hard', 'sourceRevision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(), 'engineScriptSha256': source_hash, 'harnessSha256': hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(), 'startedAt': utc(), 'piVersion': subprocess.check_output(['pi', '--version'], text=True).strip(), 'prompt': PROMPT, 'settings': SETTINGS, 'players': []}
    if meta['settings'] != SETTINGS or meta['prompt'] != PROMPT or meta['engineScriptSha256'] != source_hash:
        raise ValueError('Resume settings, prompt or engine hash mismatch')
    with tempfile.TemporaryDirectory(prefix='dungeon-experiment-1-') as td:
        prior = {p['id']: p for p in meta['players']}
        players = [Player(i, n, m, cfg, pathlib.Path(td), prior.get(i)) for i, n, m in MODELS]
        meta['players'] = [p.p for p in players]
        def save():
            with LOCK:
                text = json.dumps(meta, separators=(',', ':')).replace(cfg['apiKey'], '[REDACTED]')
                temporary = CHECKPOINT.with_suffix('.tmp')
                temporary.write_text(text)
                temporary.chmod(0o600)
                temporary.replace(CHECKPOINT)
        def play(player):
            while not player.finished():
                player.call(save)
            with LOCK:
                player.finish()
                save()
            return player.p
        try:
            save()
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
                list(pool.map(play, players))
            meta['completedAt'] = utc()
            save()
            for p in players:
                print('RESULT', p.p['id'], p.p['stopReason'], json.dumps(p.obs), flush=True)
        finally:
            for p in players:
                p.game.close()

if __name__ == '__main__':
    main()
