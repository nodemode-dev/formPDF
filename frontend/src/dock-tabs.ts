import type { DockAppTab } from './dock/adapter';
import { dockIcon } from './dock/icons';
import { api } from './io/api';
import { termuxAllow, termuxCheck, termuxRun, termuxState } from './io/android';
import { el, q, setDisabled, setHidden, setText } from './ui/dom';

interface Entry { id: string; name: string; kind: string }
interface Info { provider: string; label: string; model: string; providers: { active: string; list: Entry[] } }

export interface ProviderHooks { ask(): void; settings(): void }

const PROVIDERS_HTML = `<div class="fs-dock-own">
<p class="fs-note">The Assistant tab and the other AI tools ask the provider chosen here, with your own key. Nothing is sent until you ask.</p>
<label class="fs-dock-own-row"><span>Provider</span><select class="fs-input" data-p="pick"><option value="off">Off</option><option value="agent">Your agent</option></select></label>
<p class="fs-note" data-p="now" aria-live="polite"></p>
<div class="fs-dock-own-btns"><button class="fs-btn fs-btn-sm fs-btn-primary" type="button" data-p="ask">Ask about the open PDF</button><button class="fs-btn fs-btn-sm" type="button" data-p="prefs">Provider settings</button></div>
</div>`;

export function providersTab(h: ProviderHooks): DockAppTab {
  return {
    id: 'providers',
    label: 'Providers',
    icon: dockIcon('providers', 14),
    mount: (host) => {
      const root = el(PROVIDERS_HTML);
      host.appendChild(root);
      const pick = q<HTMLSelectElement>(root, '[data-p="pick"]');
      let sig = '';
      const fill = (s: Info): void => {
        const next = s.providers.list.map((e) => `${e.id}:${e.name}`).join('|');
        if (next !== sig) {
          sig = next;
          for (const o of Array.from(pick.querySelectorAll('option')).slice(2)) o.remove();
          for (const e of s.providers.list) {
            const o = document.createElement('option');
            o.value = e.id;
            o.textContent = e.name;
            pick.appendChild(o);
          }
        }
        if (pick.value !== s.provider) pick.value = s.provider;
        setText(q(root, '[data-p="now"]'), s.provider === 'off' ? 'The AI tools are off.' : s.provider === 'agent' ? 'Questions wait for your agent to answer them through MCP.'
          : s.model ? `Answers come from ${s.label} (${s.model}).` : `Choose a model for ${s.label} in Provider settings.`);
        setDisabled(q<HTMLButtonElement>(root, '[data-p="ask"]'), s.provider === 'off');
      };
      const load = (): void => { void api.get<Info>('/api/ai/settings').then(fill).catch(() => undefined); };
      pick.addEventListener('change', () => { void api.post<Info>('/api/ai/settings', { provider: pick.value }).then((s) => { fill(s); window.dispatchEvent(new CustomEvent('fs-ai-settings')); }).catch(() => load()); });
      q(root, '[data-p="ask"]').addEventListener('click', () => h.ask());
      q(root, '[data-p="prefs"]').addEventListener('click', () => h.settings());
      window.addEventListener('fs-ai-settings', load);
      load();
      return () => window.removeEventListener('fs-ai-settings', load);
    },
  };
}

const TERMUX_AGENTS: ReadonlyArray<{ bin: string; label: string; install: string }> = [
  { bin: 'claude', label: 'Claude Code', install: 'npm install -g @anthropic-ai/claude-code' },
  { bin: 'codex', label: 'Codex', install: 'npm install -g @openai/codex' },
  { bin: 'opencode', label: 'OpenCode', install: 'npm install -g opencode-ai' },
  { bin: 'grok', label: 'Grok Build', install: 'curl -fsSL https://x.ai/cli/install.sh | bash' },
];

const TERMUX_HTML = `<div class="fs-dock-own">
<p class="fs-note" data-t="say" aria-live="polite">Looking for Termux.</p>
<ol class="fs-dock-own-steps" data-t="steps" hidden>
<li><span>Allow FormPDF to run commands in Termux.</span> <button class="fs-btn fs-btn-sm" type="button" data-t="allow">Allow</button></li>
<li><span>In Termux, run this line once, then come back:</span> <code>echo allow-external-apps=true &gt;&gt; ~/.termux/termux.properties &amp;&amp; termux-reload-settings</code></li>
</ol>
<div class="fs-dock-own-list" data-t="list"></div>
<div class="fs-dock-own-btns"><button class="fs-btn fs-btn-sm" type="button" data-t="check">Check again</button></div>
</div>`;

export function termuxTab(): DockAppTab {
  return {
    id: 'termux',
    label: 'Termux agents',
    icon: dockIcon('termux', 14),
    mount: (host) => {
      const root = el(TERMUX_HTML);
      host.appendChild(root);
      const list = q(root, '[data-t="list"]');
      const rows = TERMUX_AGENTS.map((a) => {
        const row = el(`<div class="fs-dock-own-agent" hidden><span class="fs-dock-own-name"></span><span class="fs-note"></span><button class="fs-btn fs-btn-sm" type="button" hidden>Start</button></div>`);
        setText(q(row, '.fs-dock-own-name'), a.label);
        q(row, 'button').addEventListener('click', () => { void termuxRun(a.bin).then((ok) => { if (!ok) setText(q(root, '[data-t="say"]'), `${a.label} could not be started in Termux.`); }); });
        list.appendChild(row);
        return { a, row };
      });
      const say = (text: string): void => setText(q(root, '[data-t="say"]'), text);
      const check = async (): Promise<void> => {
        const st = termuxState();
        setHidden(q(root, '[data-t="steps"]'), !st.installed);
        if (!st.installed) {
          say('Claude Code, Codex, OpenCode and Grok Build run on this device inside Termux. Install Termux from F-Droid or GitHub, then check again.');
          for (const { row } of rows) setHidden(row, true);
          return;
        }
        setDisabled(q<HTMLButtonElement>(root, '[data-t="allow"]'), st.permission);
        if (!st.permission) { say('Termux is installed. Two steps let FormPDF start agents in it:'); return; }
        say('Asking Termux which agents it has.');
        const got = await termuxCheck(TERMUX_AGENTS.map((a) => a.bin));
        if (!got.ok) {
          say(got.error ? `Termux did not run the check: ${got.error}. The second step below may be missing.` : 'Termux did not answer. The second step below may be missing.');
          return;
        }
        setHidden(q(root, '[data-t="steps"]'), true);
        say('Agents start in a new Termux session. Each one asks you to sign in the first time.');
        for (const { a, row } of rows) {
          const has = got.found.includes(a.bin);
          setHidden(row, false);
          setText(q(row, '.fs-note'), has ? 'In Termux' : `Not found in Termux. Install it there: ${a.install}`);
          setHidden(q(row, 'button'), !has);
        }
      };
      q(root, '[data-t="allow"]').addEventListener('click', () => { void termuxAllow().then(() => check()); });
      q(root, '[data-t="check"]').addEventListener('click', () => void check());
      void check();
    },
  };
}
