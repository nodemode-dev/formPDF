import { Catalogue } from './automation/catalogue';
import { DEMOS, seedLoanMarks, type Anchor, type DemoId } from './demos/catalog';
import type { DockProgramStatus } from './dock/adapter';
import { Dock } from './dock/dock';
import { DOCK_KEY, formpdfDock, isDockCombo, setDockTourSeen } from './dock-adapter';
import { api } from './io/api';
import { onAndroid } from './io/android';
import { events } from './io/events';
import { loadWindowKey } from './io/window-key';
import { Extensions } from './ext/extensions';
import { AgentBridge } from './live/agent';
import { LiveClient } from './live/socket';
import type { CreateKind } from './pdf/intent';
import { ensureWorkbench, openWorkbench, type AppHooks, type DemoOpen, type DocState } from './pdf/workbench';
import './tools';
import { agentsDialog, applyLang, helpDialog, preferencesDialog, shortcutsDialog } from './ui/app-dialogs';
import { Batch } from './ui/batch';
import { comboOf, type Command } from './ui/commands';
import { anyDialogOpen, confirmAction, promptName } from './ui/dialogs';
import { language, setLanguage, startLanguage, startPageTranslator, tf } from './ui/i18n';
import { startMenuEntry } from './ui/desktop-entry';
import { docusignEnvelopes, docusignSend } from './ui/docusign';
import { netdocsOpen, netdocsSave } from './ui/netdocs';
import { isLang } from './ui/i18n/langs';
import { revealApp } from './ui/dom';
import { enhanceAllSelects } from './ui/dropdown';
import { Home } from './ui/home';
import { Palette } from './ui/palette';
import { Reviews } from './ui/reviews';
import { offerResume } from './ui/resume';
import { applyTheme } from './ui/themes';
import { toast } from './ui/toast';
import { syncScale, zoomIn, zoomOut, zoomReset } from './ui/ui-scale';
import { VERSION } from './version';

const AGENT_NAMES = { claude: 'Claude Code', codex: 'Codex', opencode: 'OpenCode', grok: 'Grok Build', cursor: 'Cursor', antigravity: 'Antigravity', ollama: 'Ollama' } as const;
type AgentId = keyof typeof AGENT_NAMES;
const INSTALL_LABELS: Record<AgentId, string> = { claude: 'Install Claude Code', codex: 'Install Codex', opencode: 'Install OpenCode', grok: 'Install Grok Build', cursor: 'Install Cursor', antigravity: 'Install Antigravity', ollama: 'Install Ollama' };

function dockWasOpen(): boolean {
  try { return (JSON.parse(localStorage.getItem(DOCK_KEY) ?? '{}') as { open?: unknown }).open === true; } catch { return false; }
}

export async function startApp(): Promise<void> {
  if (onAndroid()) document.documentElement.classList.add('fs-android');
  applyTheme();
  await loadWindowKey();
  await startLanguage(() => api.settings().then((s) => s.language));
  startPageTranslator();
  void startMenuEntry();
  void syncScale();
  document.title = `FormPDF ${VERSION}`;
  const live = new LiveClient(navigator.platform || 'window');
  let agentAccess = 'ask';
  const setAccess = (mode: string): void => {
    agentAccess = mode;
    live.setAgents(mode === 'allowed');
    void api.setSettings({ outsideAgents: mode }).catch(() => undefined);
  };
  let tourSeen: boolean | null = null;
  const keepTour = (on: boolean): void => {
    tourSeen = on;
    setDockTourSeen(on);
    void api.setSettings({ agentTourSeen: on }).catch(() => undefined);
  };
  const tourAgain = (): boolean => {
    const now = dock.isOpen();
    keepTour(now);
    if (now) requestAnimationFrame(() => void dock.guide());
    return now;
  };
  const agentHooks = { agentAccess: () => agentAccess, setAccess, tourAgain };
  events.start();
  let docNow: DocState | null = null;
  let claudeFirstUntil = dockWasOpen() ? performance.now() + 8000 : 0;
  const docked = formpdfDock({
    live,
    context: () => (docNow ? `formpdf window: ${docNow.name} open, page ${docNow.page} of ${docNow.pages}, ${docNow.tab} tab, doc id ${docNow.id}${docNow.path ? `, file ${docNow.path}` : ''}${docNow.dirty ? ', unsaved changes' : ''}` : 'formpdf window: no PDF open'),
    note: () => (docNow ? `with ${docNow.name} open` : ''),
    fail: (err) => toast(err instanceof Error ? err.message : String(err), 'error'),
    page: (n) => { if (!bench.showPage(n)) toast('Open the PDF in the window to go to that page'); },
    handoff: (session) => void dock.claude(undefined, session),
    settings: () => hooks.agents(),
    layerOpen: anyDialogOpen,
    setAccess: (mode) => setAccess(mode),
    claudeFirst: () => { const on = performance.now() < claudeFirstUntil; claudeFirstUntil = 0; return on; },
    missing: () => void claudeMissing(),
    ask: () => { if (bench.hasDoc) bench.commands.run('tool-ai-ask'); else toast('Open a PDF first'); },
    aiSettings: () => hooks.preferences(),
    firstRun: () => {
      if (tourSeen !== false || anyDialogOpen()) return false;
      keepTour(true);
      return true;
    },
  });
  const dock = new Dock(docked.adapter);
  const agentNow = async (kind: AgentId): Promise<DockProgramStatus | null> => {
    try { return (await docked.adapter.agentStatus?.())?.[kind] ?? null; } catch { return null; }
  };
  const installAgent = async (kind: AgentId, missing = false): Promise<void> => {
    const now = await agentNow(kind);
    const lead = missing
      ? tf('{0} is not on this computer yet. formpdf can install it with its maker’s own command, run in a terminal tab in the dock:', AGENT_NAMES[kind])
      : tf('formpdf installs {0} with its maker’s own command, run in a terminal tab in the dock:', AGENT_NAMES[kind]);
    if (!(await confirmAction(INSTALL_LABELS[kind], `${lead} ${now?.install ?? ''}`.trim(), INSTALL_LABELS[kind]))) return;
    await dock.install(kind);
  };
  const claudeMissing = async (): Promise<void> => {
    if ((await agentNow('claude'))?.installed === false) await installAgent('claude', true);
  };
  const openDock = (): void => {
    if (dock.isOpen()) { dock.toggle(false); return; }
    if (dock.activeTab() === null) claudeFirstUntil = performance.now() + 8000;
    dock.toggle(true);
  };
  const claudeTab = async (): Promise<void> => {
    if (dock.isShowing('claude')) { dock.toggle(false); return; }
    if (!dock.isOpen() && dock.activeTab() === null) { openDock(); return; }
    if ((await agentNow('claude'))?.installed === false) { await installAgent('claude', true); return; }
    await dock.show('claude');
  };
  const terminalTab = async (): Promise<void> => {
    if (dock.isShowing('shell')) { dock.toggle(false); return; }
    if (!dock.isOpen() && dock.activeTab() === null) { dock.toggle(true); return; }
    await dock.show('shell');
  };
  live.onConsent = (id, args) => docked.desk.arrive(id, args);
  live.onWithdrawn = (id) => docked.desk.gone(id);
  const dockCmds: Command[] = [
    { id: 'view-agent-dock', label: 'Show agent dock and terminal', keys: ['Mod+J'], words: ['terminal', 'shell', 'console', 'dock', 'agent'], run: () => openDock() },
    { id: 'agent-claude-code', label: 'Claude Code in the dock', keys: ['Shift+Mod+J'], words: ['claude', 'agent', 'ai', 'terminal'], run: () => void claudeTab() },
    { id: 'agent-chat', label: 'Chat with Claude about this PDF', keys: ['Alt+Mod+J'], words: ['claude', 'chat', 'ask', 'ai', 'assistant'], run: () => void dock.show('chat') },
    { id: 'view-new-terminal', label: 'New terminal', words: ['shell', 'console', 'bash', 'zsh'], run: () => void dock.newTerminal() },
    { id: 'view-terminal', label: 'Terminal', words: ['shell', 'console', 'bash', 'zsh', 'powershell'], run: () => void terminalTab() },
    { id: 'agent-tour-again', label: 'Show agent dock tour again', words: ['tour', 'guide', 'help', 'dock', 'agent'], run: () => { if (!tourAgain()) toast('The tour starts the next time you open the agent dock.'); } },
    ...(Object.keys(AGENT_NAMES) as AgentId[]).map((kind): Command => ({ id: `agent-install-${kind}`, label: INSTALL_LABELS[kind], words: ['install', 'setup', 'agent', kind], run: () => void installAgent(kind) })),
  ];
  if (onAndroid()) for (const c of dockCmds) if (c.id !== 'view-agent-dock') Object.assign(c, { enabled: () => false, why: () => 'Not available on Android' });
  const ndOpen: Command = { id: 'netdocs-open', label: 'Open from NetDocuments…', words: ['netdocuments', 'document management', 'dms', 'cabinet', 'workspace', 'matter'], run: () => netdocsOpen((path) => open({ path })) };
  const dsList: Command = { id: 'docusign-envelopes', label: 'DocuSign envelopes…', words: ['docusign', 'signed copy', 'envelope status', 'signatures'], run: () => docusignEnvelopes((path) => open({ path })) };
  const scaleCmds: Command[] = [
    { id: 'view-ui-zoom-in', label: 'Interface Zoom In', words: ['interface size', 'bigger', 'larger', 'scale', 'zoom'], run: () => void zoomIn() },
    { id: 'view-ui-zoom-out', label: 'Interface Zoom Out', words: ['interface size', 'smaller', 'scale', 'zoom'], run: () => void zoomOut() },
    { id: 'view-ui-actual-size', label: 'Interface Actual Size', words: ['interface size', '100%', 'reset', 'scale', 'zoom'], run: () => void zoomReset() },
  ];
  const connectCmds: Command[] = [
    ndOpen,
    { id: 'netdocs-save', label: 'Save to NetDocuments…', words: ['netdocuments', 'new version', 'check in', 'ndoffice', 'upload', 'dms'], enabled: () => bench.hasDoc,
      run: () => { if (docNow) netdocsSave({ doc: docNow.id, save: (send) => bench.saveThrough(send) }); } },
    { id: 'docusign-send', label: 'Send for signature with DocuSign…', words: ['docusign', 'e-signature', 'esign', 'signers', 'envelope', 'send to sign'], enabled: () => bench.hasDoc,
      run: () => { if (docNow) docusignSend({ ready: () => bench.readyCopy(), name: docNow.name, open: (path) => open({ path }) }); } },
    dsList,
  ];
  let echoKey = '';
  const noteEcho = (state: DocState | null): void => {
    if (!state?.path || state.key === echoKey || !/Win/i.test(navigator.platform || navigator.userAgent)) return;
    echoKey = state.key;
    void api.get<{ echo: { echo: boolean } }>(`/api/netdocs/link?doc=${encodeURIComponent(state.id)}`)
      .then((r) => { if (r.echo.echo) toast('This PDF came from NetDocuments through ndOffice. When you are done, use File > Save to NetDocuments to check it back in.', 'info', 12000); })
      .catch(() => undefined);
  };

  const hooks: AppHooks = {
    home: () => home.open(),
    shown: () => home.close(),
    help: () => helpDialog(),
    shortcuts: (cmds) => shortcutsDialog(cmds),
    preferences: () => preferencesDialog(agentHooks),
    agents: () => agentsDialog(agentHooks),
    doc: (state) => { docNow = state; live.setDoc(state); noteEcho(state); },
    palette: () => palette.show(),
  };
  const homeCmds: Command[] = [
    { id: 'home-open', label: 'Open a PDF…', keys: ['Mod+O'], words: ['file', 'load'], run: () => home.root.querySelector<HTMLElement>('[data-a="open"]')?.click() },
    { id: 'home-path', label: 'Open a PDF by path…', words: ['file', 'location'], run: () => home.root.querySelector<HTMLElement>('[data-a="path"]')?.click() },
    { id: 'home-pictures', label: 'Create PDF from pictures…', words: ['images', 'scan', 'photos', 'jpg', 'png'], run: () => open({ create: 'pictures' }) },
    { id: 'home-merge', label: 'Merge PDFs…', words: ['combine', 'join', 'append'], run: () => open({ create: 'files' }) },
    { id: 'home-scan', label: 'Scan…', words: ['scanner', 'scan to pdf', 'paper', 'feeder'], run: () => open({ scan: true }) },
    { id: 'home-recent', label: 'Recent PDFs', words: ['history', 'last'], run: () => home.show('recent') },
    { id: 'home-batch', label: 'Batch: run an action on many PDFs', words: ['batch', 'many files', 'bulk', 'folder', 'action wizard', 'bates'], run: () => home.show('batch') },
    { id: 'home-reviews', label: 'Reviews: comments across your PDFs', words: ['review tracker', 'track review', 'reviewers', 'comments', 'shared review'], run: () => home.show('reviews') },
    { id: 'home-office', label: 'Create PDF from Office files…', words: ['word', 'docx', 'powerpoint', 'pptx', 'excel', 'xlsx', 'convert to pdf', 'libreoffice'], run: () => open({ create: 'files' }) },
    { id: 'home-help', label: 'formpdf Help', keys: ['F1'], run: () => hooks.help() },
    { id: 'home-shortcuts', label: 'Keyboard shortcuts', keys: ['Mod+/'], run: () => hooks.shortcuts(bench.commands) },
    { id: 'home-prefs', label: 'Preferences…', keys: ['Mod+,'], words: ['settings', 'theme', 'dark', 'light'], run: () => hooks.preferences() },
    { id: 'home-agents', label: 'Agents and MCP…', words: ['claude', 'codex', 'cursor', 'mcp'], run: () => hooks.agents() },
    ndOpen,
    dsList,
    ...dockCmds,
    ...scaleCmds,
  ];
  const palette = new Palette({
    commands: () => (bench.isOpen ? bench.commands.all() : [...homeCmds, ...bench.commands.all().filter((c) => !homeCmds.includes(c) && !/^pdf-(open|create|help|shortcuts|preferences|agents|palette|home)/.test(c.id))]),
    enabled: (c) => (homeCmds.includes(c) ? true : bench.commands.enabled(c)),
    why: (c) => c.why?.() ?? (bench.hasDoc ? 'Not available right now' : 'Open a PDF first'),
    run: (c) => { if (homeCmds.includes(c)) c.run(); else bench.commands.run(c.id); },
  });
  const bench = ensureWorkbench(hooks);
  bench.commands.add(...dockCmds, ...scaleCmds, ...connectCmds);
  document.addEventListener('fs-run-command', (e) => { const id = (e as CustomEvent<unknown>).detail; if (id === 'docusign-send') bench.commands.run(id); });
  window.addEventListener('keydown', (e) => {
    if (!isDockCombo(e) || anyDialogOpen()) return;
    if (!e.shiftKey && !e.altKey) {
      e.preventDefault();
      e.stopPropagation();
      if (!e.repeat) openDock();
      return;
    }
    const cmd = bench.commands.forCombo(comboOf(e));
    if (!cmd || !dockCmds.includes(cmd) || onAndroid()) return;
    e.preventDefault();
    e.stopPropagation();
    cmd.run();
  }, true);
  dock.mount(document.body);
  const openDemo = async (id: DemoId): Promise<void> => {
    const d = DEMOS.find((x) => x.id === id);
    if (!d) return;
    try {
      const base = `${import.meta.env.BASE_URL}demos/${d.id}/`;
      const res = await fetch(base + d.file);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const file = new File([await res.blob()], d.file, { type: 'application/pdf' });
      const annots = d.marks ? seedLoanMarks(((await (await fetch(`${base}marks.json`)).json()) as { anchors: Record<string, Anchor> }).anchors) : undefined;
      bench.setViewer(false);
      open({ demo: { file, title: d.title, tab: d.tab, annots, find: d.find } });
    } catch (err) { toast(tf('The {0} demo could not be opened: {1}', d.title, err instanceof Error ? err.message : String(err)), 'error'); }
  };
  const demoCmds: Command[] = DEMOS.map((d) => ({ id: `demo-${d.id}`, label: `Demo: ${d.title}`, group: 'Help', words: ['demo', 'sample', 'example', 'try'], run: () => void openDemo(d.id) }));
  bench.commands.add(...demoCmds);
  bench.refreshMenus();
  const open =(o: { file?: File; demo?: DemoOpen; path?: string; recent?: string; create?: CreateKind; files?: File[]; scan?: boolean; restore?: { page: number; tab: string; dirty: boolean } }): void => { openWorkbench({ ...o, app: hooks }); };

  const home = new Home({
    openFiles: (files) => { if (files[0]) open({ file: files[0] }); },
    viewFiles: (files) => { if (files[0]) { bench.setViewer(true); open({ file: files[0] }); } },
    openPath: () => void promptName('Open a PDF by path', '', 'Open').then((p) => { if (p) open({ path: p }); }),
    openRecent: (id) => open({ recent: id }),
    create: (kind, files) => open({ create: kind, files }),
    scan: () => open({ scan: true }),
    preferences: hooks.preferences,
    agents: hooks.agents,
    help: hooks.help,
    demo: (id) => void openDemo(id),
  });

  bench.captions.add(home.root.querySelector<HTMLElement>('.fs-home-drag') as HTMLElement);
  new Batch(home.root.querySelector<HTMLElement>('[data-page="batch"]') as HTMLElement);
  const reviews = new Reviews(home.root.querySelector<HTMLElement>('[data-page="reviews"]') as HTMLElement, (id) => open({ recent: id, restore: { page: 1, tab: 'comment', dirty: false } }));
  home.onView = (v) => { if (v === 'reviews') void reviews.load(); };

  const catalogue = new Catalogue(() => bench.commands, () => homeCmds);
  bench.commands.onChange = () => catalogue.mirror();
  catalogue.mirror();
  (window as unknown as { formpdf?: { catalogue: Catalogue } }).formpdf = { catalogue };
  const extensions = new Extensions({ bench: () => bench, showBench: () => { openWorkbench({ app: hooks }); }, catalogue: () => catalogue });
  const bridge = new AgentBridge({ bench: () => bench, catalogue: () => catalogue, extensions: () => extensions });
  live.onTool = (name, args) => bridge.run(name, args);
  live.connect();

  window.addEventListener('keydown', (e) => {
    if (bench.isOpen || anyDialogOpen()) return;
    const combo = comboOf(e);
    if (combo === 'Mod+O') { e.preventDefault(); home.root.querySelector<HTMLElement>('[data-a="open"]')?.click(); }
    else if (combo === 'F1') { e.preventDefault(); helpDialog(); }
    else if (combo === 'Mod+/') { e.preventDefault(); shortcutsDialog(bench.commands); }
    else if (combo === 'Mod+,') { e.preventDefault(); hooks.preferences(); }
    else if (combo === 'Mod+K') { e.preventDefault(); palette.show(); }
  });

  window.addEventListener('dragover', (e) => { if (e.dataTransfer?.types.includes('Files')) e.preventDefault(); });
  window.addEventListener('drop', (e) => {
    if (e.defaultPrevented || !e.dataTransfer?.files.length) return;
    e.preventDefault();
    if (anyDialogOpen()) return;
    const files = Array.from(e.dataTransfer.files);
    if (bench.isOpen) void bench.dropped(files);
    else void home.dropped(files);
  });

  const openPaths = (paths: string[]): void => { const p = paths.find((x) => /\.pdf$/i.test(x)); if (p) open({ path: p }); };
  (window as unknown as { __formpdfOpen?: (paths: string[]) => void }).__formpdfOpen = openPaths;

  enhanceAllSelects(document);
  try {
    const settings = await api.settings();
    tourSeen ??= settings.agentTourSeen === true;
    agentAccess = settings.outsideAgents === 'ask' || settings.outsideAgents === 'allowed' || settings.outsideAgents === 'blocked' ? settings.outsideAgents : settings.agentsAllowed ? 'allowed' : 'ask';
    live.setAgents(agentAccess === 'allowed');
    applyLang(typeof settings.spellLang === 'string' ? settings.spellLang : '');
    if (isLang(settings.language) && settings.language !== language()) void setLanguage(settings.language);
    if (settings.sealNote === 'words') {
      toast('The Claude Code folder and first message are now protected from changes made outside formpdf. Yours were saved before that, so Agent access is back to Ask this once. Check them in Preferences > Plugins > Outside Agents, then set Agent access again.', 'info', 20000);
      void api.setSettings({ sealNote: '' }).catch(() => undefined);
    }
  } catch { toast('The formpdf engine is not answering yet; retrying.', 'error'); }
  const files = new URLSearchParams(location.search).getAll('open').filter(Boolean);
  home.open();
  if (!files.length) void offerResume(home.root.querySelector<HTMLElement>('[data-page="start"] .fs-home-sub') as HTMLElement, (id, restore) => openWorkbench({ recent: id, restore, app: hooks }));
  if (files.length) {
    history.replaceState(null, '', location.pathname);
    openPaths(files);
  }
  void Promise.race([document.fonts.ready, new Promise((done) => setTimeout(done, 2500))]).then(revealApp, revealApp);
}
