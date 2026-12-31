using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;
using UnityEngine.UI;

// ---- scenario / log schema (scripts/export_scenarios.py, scripts/export_log_driven.py) -----

// Scenario-pack metadata (scenarios/packs/<id>.json → meta.packId/labels/outlets/streams/knobs/eventIds
// written by scripts/export_scenarios.py pack_meta). Every field is a flat string/number list so
// JsonUtility can read it; files exported before packs have none of these and fall back to the
// built-in smartwatch defaults below.
[Serializable]
public class LogLabelItem
{
    public string id;
    public string label;
}

[Serializable]
public class LogLabels
{
    public LogLabelItem[] groups;
    public LogLabelItem[] roles;
    public LogLabelItem[] behaviors;
    public LogLabelItem[] events;
    public string disabledMetric;
    public string roleFallback;
}

[Serializable]
public class LogOutletInfo
{
    public string id;
    public string label;
    public string kind;
    public float reach;
    public float credibility;
}

[Serializable]
public class LogStreamInfo
{
    public string id;
    public string type;
    public string label;
    public string credLabel;
    public string note;
}

[Serializable]
public class LogKnobInfo
{
    public string key;
    public string type;
    public string min;
    public string max;
    public string defaultValue;
    public string label;
}

[Serializable]
public class LogMeta
{
    public string scenarioId;
    public int order;
    public string shortName;
    public string title;
    public string desc;
    public string source;
    public string arm;
    public string condition;
    public int seed;
    public int rounds;
    public int agents;
    public int eventCount;
    public int messageCount;
    public int expressionCount;
    public int shotCount;
    public float total;
    public int t50;
    public bool validated;
    public string generatedBy;
    public string stats;
    public string displayNote;
    public string textNote;
    public LogTextLayer textLayer;
    public string packId;
    public string packTitle;
    public LogLabels labels;
    public LogOutletInfo[] outlets;
    public LogStreamInfo[] streams;
    public LogKnobInfo[] knobs;
    public string[] eventIds;
}

// Text layer provenance: llm lines were written by the model from each sender's group profile +
// round state; scenario lines are the scenario file's own wording; the rest fall back to templates.
[Serializable]
public class LogTextLayer
{
    public string source;
    public string promptVersion;
    public string model;
    public float temperature;
    public string generatedAt;
    public int llm;
    public int scenario;
    public int template;
}

[Serializable]
public class LogEvent
{
    public string event_id;
    public int round;
    public string message_id;
    public string sender;
    public string recipient;
    public float belief_before;
    public float belief_after;
    public float trust;
    public float confidence;
}

[Serializable]
public class LogMessage
{
    public string message_id;
    public string expression_id;
    public int round;
    public string sender;
    public string sender_role;
    public string kind;
    public string visibility;
    public string channel;
    public string text;
    public string text_source;   // "llm" | "scenario" | "template"
    public string template_text;
    public string sdqc;
    public float stance;
    public float influence;
    public int recipients;
    public float max_delta;
    public string top_event_id;
    public string top_recipient;
    public float top_belief_before;
    public float top_belief_after;
}

[Serializable]
public class LogShot
{
    public string shot_id;
    public string rule;
    public string rule_title;
    public string rule_note;
    public string layout;
    public string event_id;
    public string message_id;
    public string expression_id;
    public int round;
    public int round_index;
    public float t0;
    public float dur;
    public string speaker;
    public string speaker_group;
    public string role_label;
    public string channel_tag;
    public string attitude;
    public string attitude_rule;
    public string sdqc;
    public string kind;
    public string visibility;
}

[Serializable]
public class LogData
{
    public LogMeta meta;
    public LogEvent[] events;
    public LogMessage[] messages;
    public LogShot[] shots;
    public DemoRound[] rounds;
}

// Status file written atomically by scripts/sandbox_runner.py --progress-file while a background
// re-run is in flight (stage "run" per round) and when it lands ("done" or "error").
[Serializable]
public class SandboxProgress
{
    public string stage;
    public string scenarioId;
    public string title;
    public string path;
    public string error;
    public int round;
    public int rounds;
    public float elapsed;
    public float final;
    public int t50;
}

// Scenario library + observer console built on the log-driven film. Every scenario is one engine
// run exported by scripts/export_scenarios.py: the film (回放) replays the director-rule shots of
// the selected scenario, the observer (观测) lets you pick any round, any of the 50 agents, and
// read their state, belief history and that round's deliveries / messages. Nothing shown here is
// scripted: lines, states and numbers are read from the scenario JSON.
public partial class LogDrivenDemo : MonoBehaviour
{
    private static readonly Color Paper = new Color(0.96f, 0.91f, 0.81f, 1f);
    private static readonly Color Parchment = new Color(0.98f, 0.94f, 0.85f, 0.97f);
    private static readonly Color Ink = new Color(0.10f, 0.08f, 0.07f, 1f);
    private static readonly Color BubbleInk = new Color(0.155f, 0.105f, 0.068f, 1f);
    private static readonly Color BubbleCream = new Color(0.985f, 0.95f, 0.875f, 1f);
    private static readonly Color Brown = new Color(0.42f, 0.29f, 0.16f, 1f);
    private static readonly Color RoleInk = new Color(0.44f, 0.36f, 0.27f, 1f);
    private static readonly Color MutedInk = new Color(0.30f, 0.26f, 0.22f, 1f);
    private static readonly Color GoldInk = new Color(0.54f, 0.41f, 0.14f, 1f);
    private static readonly Color GoldActive = new Color(0.85f, 0.62f, 0.18f, 1f);
    private static readonly Color GoldLight = new Color(1f, 0.92f, 0.55f, 1f);
    private static readonly Color DarkPlate = new Color(0.20f, 0.13f, 0.07f, 0.86f);
    private static readonly Color CellNormal = new Color(0.955f, 0.915f, 0.83f, 1f);
    private static readonly Color CellSelected = new Color(1f, 0.885f, 0.58f, 1f);
    private static readonly Color RowPaper = new Color(0.99f, 0.96f, 0.89f, 1f);
    private static readonly Color RowPaperB = new Color(0.985f, 0.95f, 0.87f, 1f);
    private static readonly Color TileBg = new Color(0.945f, 0.905f, 0.825f, 1f);
    private static readonly Color TrackGrey = new Color(0.84f, 0.85f, 0.86f, 1f);
    private static readonly Color RowInk = new Color(0.30f, 0.26f, 0.22f, 1f);

    private static readonly Color[] GroupColors =
    {
        new Color(0.88f, 0.35f, 0.35f), new Color(0.85f, 0.64f, 0.35f),
        new Color(0.29f, 0.56f, 0.85f), new Color(0.48f, 0.60f, 0.35f),
        new Color(0.35f, 0.68f, 0.54f)
    };
    private static readonly string[] GroupIds = { "A", "B", "C", "D", "E" };

    // Built-in smartwatch wording (the default pack); ApplyMetaLabels overlays a scenario's own
    // meta.labels on top so a pack can rename groups / roles / behaviors without code changes.
    private static readonly string[] DefaultGroupLabels = { "工程师", "科技记者", "公司公关", "重度用户", "分析师" };
    private static readonly Dictionary<string, string> DefaultBehaviorLabels = new Dictionary<string, string>
    {
        { "disabled", "已关闭上传" }, { "feature_on", "仍开启上传" }, { "stay", "保持默认" },
    };
    private static readonly Dictionary<string, string> DefaultRoleLabels = new Dictionary<string, string>
    {
        { "engineer", "工程师" }, { "journalist", "科技记者" }, { "company", "公司公关" },
        { "heavy_user", "重度用户" }, { "analyst", "分析师" }, { "media", "科技媒体" },
    };
    private const string DefaultRoleFallback = "媒体";
    private const string DefaultDisabledMetric = "终局关闭上传人数";
    private static readonly Dictionary<string, string> DefaultEventLabels = new Dictionary<string, string>
    {
        { "e01_prebunk", "协议说明" }, { "e02_engineer_leak", "工程师私下透露" }, { "e03_media_story", "科技日报首发报道" },
        { "e04_journalist_question", "记者追问" }, { "e05_company_clarify", "公司内部澄清" }, { "e06_user_disables", "用户关闭上传" },
        { "e07_analyst_audit", "分析师提议审计" }, { "e08_media_followup", "媒体跟进" }, { "e09_company_debunk", "公司公开辟谣" },
        { "e10_audit_result", "独立审计结果" }, { "e11_user_residual", "用户残留担忧" }, { "e12_final_announcement", "最终公告" },
        { "e13_platform_takedown", "平台撤下话题" },
    };

    private static string[] GroupLabels = (string[])DefaultGroupLabels.Clone();
    private static Dictionary<string, string> BehaviorLabels = new Dictionary<string, string>(DefaultBehaviorLabels);
    private static Dictionary<string, string> RoleLabels = new Dictionary<string, string>(DefaultRoleLabels);
    private static Dictionary<string, string> EventLabels = new Dictionary<string, string>(DefaultEventLabels);
    private static string RoleFallbackLabel = DefaultRoleFallback;
    private static string DisabledMetricLabel = DefaultDisabledMetric;

    // Speech layout geometry (canvas-space, centred 1920x1080 reference).
    private static readonly Vector2 SpeechCardHome = new Vector2(-560f, 10f);
    private static readonly Vector2 SpeechBubbleHome = new Vector2(280f, 130f);
    private static readonly Vector2 SpeechEvidenceHome = new Vector2(280f, -140f);
    private static readonly Vector2 HeadlineEvidenceHome = new Vector2(0f, -205f);
    private const float SpeechEvidenceW = 980f;
    private const float HeadlineEvidenceW = 1120f;
    private const float EvidenceH = 240f;

    // Observer console geometry (top-left anchored coords in the 1920x1080 reference canvas).
    private const float ObsLeft = 105f, ObsMid = 667f, ObsRight = 1159f, ObsTop = 204f, ObsH = 732f;
    private const float ObsLeftW = 550f, ObsMidW = 480f, ObsRightW = 656f;
    private const float ObsStepSeconds = 1.6f;

    private class Scenario
    {
        public LogData log;
        public Dictionary<string, LogEvent> events = new Dictionary<string, LogEvent>();
        public Dictionary<string, LogMessage> messages = new Dictionary<string, LogMessage>();
        public bool fromSandbox;   // loaded from <repo>/runs/sandbox/scenario_*.json
        public string sourceRel;   // repo-relative source file, fed back to sandbox_runner --config
    }

    private class RosterCell
    {
        public string id;
        public string group;
        public RectTransform rt;
        public Image bg;
        public Outline outline;
        public Image strip;
        public RectTransform fillRt;
        public Image fillImg;
        public Text pct;
    }

    private class ActRow
    {
        public GameObject root;
        public RectTransform rt;
        public Image swatch;
        public Text line1;
        public Text line2;
        public string agent;
    }

    private DemoData data;
    private DemoArm armTreatment;
    private readonly List<Scenario> libraryScenarios = new List<Scenario>();
    private readonly List<Scenario> sandboxScenarios = new List<Scenario>();
    private readonly List<Scenario> scenarios = new List<Scenario>();
    private int curScn = -1;
    private LogData log;
    private Dictionary<string, LogEvent> eventById = new Dictionary<string, LogEvent>();
    private Dictionary<string, LogMessage> messageById = new Dictionary<string, LogMessage>();

    private Canvas canvas;
    private Font font;
    private Sprite white;
    private float elapsed;
    private float fixedElapsed = -1f;
    private bool videoMode;
    private bool captureMode;
    private bool sandboxSmoke;
    private bool voiceSmoke;
    private float total;

    // film state
    private bool filmPaused;
    private readonly Image[] stripFills = new Image[5];
    private readonly Text[] stripLabels = new Text[5];
    private readonly Text[] stripValues = new Text[5];
    private readonly Text[] stripOpinions = new Text[5];
    private readonly Image[] railTicks = new Image[30];
    private Transform railStripT;
    private RectTransform railStripRt;
    private Text railStartText, railEndText;
    private readonly List<Image> railMarkers = new List<Image>();
    private readonly List<int> railMarkerRounds = new List<int>();

    // header state
    private Text descText;
    private Text statsText;
    private Text statusBadgeText;
    private Text titleText;
    private Text provTextC;
    private readonly List<Image> tabBg = new List<Image>();
    private readonly List<Text> tabText = new List<Text>();
    private readonly List<RectTransform> tabRts = new List<RectTransform>();
    private Image filmBtnImg, obsBtnImg, editBtnImg;
    private Text filmBtnText, obsBtnText, editBtnText;
    private RectTransform filmBtnRt, obsBtnRt, editBtnRt;
    private Image rerunBtnImg;
    private Text rerunBtnText;
    private RectTransform rerunBtnRt;
    private readonly List<GameObject> tabGos = new List<GameObject>();

    // sandbox runner (step 2): background re-run of the current scenario at seed + 1 through
    // scripts/sandbox_runner.py, progress read from runs/sandbox/jobs/player_job.json.
    private string sandboxRepo;
    private System.Diagnostics.Process sandboxProc;
    private string sandboxProgressPath;
    private readonly StringBuilder sandboxLog = new StringBuilder();
    private readonly object sandboxLogLock = new object();
    private SandboxProgress sandboxProgress;
    private string sandboxJobLabel = "";
    private string sandboxState = "";     // "" | "run" | "done" | "error"
    private float sandboxNextPoll;
    private float sandboxHideAt = -1f;
    private GameObject sandboxBanner;
    private Text sandboxBannerText;
    private Image sandboxBannerImg;

    // observer state
    private bool obsMode;
    private int obsRound;
    private string obsAgent = "D-1";
    private bool obsPlaying;
    private float obsPlayTimer;
    private bool obsDirty;
    private GameObject obsRoot;
    private Transform shotsRootT;
    private Text rosterTitle;
    private Transform rosterContentT;
    private readonly List<RosterCell> rosterCells = new List<RosterCell>();
    private readonly Dictionary<string, int> rosterIndexById = new Dictionary<string, int>();
    private readonly Text[] rosterGroupMean = new Text[5];
    private Image detailBand;
    private Text detailBandText, detailRole;
    private Image detailFace;
    private Text detailBelief, detailOpinion, detailBehText, detailReachVoice;
    private Image detailBehChip;
    private readonly Text[] detailTileValue = new Text[6];
    private readonly RectTransform[] detailTileFillRt = new RectTransform[6];
    private readonly Image[] detailTileFillImg = new Image[6];
    private Text sparkTitle;
    private readonly RectTransform[] sparkBarRt = new RectTransform[30];
    private readonly Image[] sparkBarImg = new Image[30];
    private Text recentTitle, recentText;
    private readonly Sprite[] faceSprites = new Sprite[5];
    private Text actHeader, delivHeader, delivEmpty, sentHeader, sentEmpty;
    private readonly ActRow[] delivRows = new ActRow[5];
    private readonly ActRow[] sentRows = new ActRow[3];
    private readonly Dictionary<string, DemoAgentState> obsAgentMap = new Dictionary<string, DemoAgentState>();
    private readonly HashSet<string> spoke = new HashSet<string>();
    private readonly List<LogEvent> deliv = new List<LogEvent>();
    private readonly List<LogMessage> sent = new List<LogMessage>();

    private class SpeechBubble
    {
        public GameObject root;
        public RectTransform rt;
        public Text bodyText;
        public string body;
        public float width, height;
        public Vector2 home;
    }

    private class ShotView
    {
        public LogShot shot;
        public GameObject root;
        public CanvasGroup group;
        public RectTransform cardRt;
        public CanvasGroup cardGroup;
        public SpeechBubble bubble;
        public CanvasGroup evidenceGroup;
        public RectTransform evidenceRt;
        public Vector2 evidenceHome;
        public readonly List<Image> barFills = new List<Image>();
        public readonly List<float> barMeans = new List<float>();
        public CanvasGroup footnoteGroup;
    }

    private readonly List<ShotView> views = new List<ShotView>();
    private int curShot = -1;

    // In --capture and --video mode every clock reads the stepped frame time, so each frame is a
    // pure function of its timestamp (typewriter, bob, pops and bar sweeps included).
    private float Now
    {
        get { return fixedElapsed >= 0f ? fixedElapsed : elapsed; }
    }

    private void Awake()
    {
        Application.runInBackground = true;
        LoadData();
        sandboxRepo = FindRepoRoot();
        if (sandboxRepo != null) LoadSandboxScenarios();
        CombineScenarios();
        BuildAll();
    }

    private void Start()
    {
        var args = Environment.GetCommandLineArgs();
        videoMode = Array.IndexOf(args, "--video") >= 0;
        sandboxSmoke = Array.IndexOf(args, "--sandbox-smoke") >= 0;
        editorSmoke = Array.IndexOf(args, "--editor-smoke") >= 0;
        voiceSmoke = Array.IndexOf(args, "--voice-smoke") >= 0;
        packSmoke = Array.IndexOf(args, "--pack-smoke") >= 0;
        stageSmoke = Array.IndexOf(args, "--stage-smoke") >= 0;
        directorSmoke = Array.IndexOf(args, "--director-smoke") >= 0;
        captureMode = Array.IndexOf(args, "--capture") >= 0 || videoMode || sandboxSmoke || editorSmoke || voiceSmoke || packSmoke || stageSmoke || directorSmoke;
        if (videoMode) StartCoroutine(VideoRoutine());
        else if (sandboxSmoke) StartCoroutine(SandboxSmokeRoutine());
        else if (editorSmoke) StartCoroutine(EditorSmokeRoutine());
        else if (voiceSmoke) StartCoroutine(VoiceSmokeRoutine());
        else if (packSmoke) StartCoroutine(PackSmokeRoutine());
        else if (stageSmoke) StartCoroutine(StageSmokeRoutine());
        else if (directorSmoke) StartCoroutine(DirectorSmokeRoutine());
        else if (captureMode) StartCoroutine(CaptureRoutine());
    }

    private void Update()
    {
        if (!captureMode)
        {
            if (!obsMode && !editMode && !packMode && !stageMode && !directorMode && !filmPaused) elapsed += Time.deltaTime;
            HandleInput();
            PollSandbox();
            UpdateSandboxBanner();
        }
        if (obsMode)
        {
            if (obsPlaying && !captureMode)
            {
                obsPlayTimer += Time.deltaTime;
                if (obsPlayTimer >= ObsStepSeconds)
                {
                    obsPlayTimer = 0f;
                    if (obsRound < RoundsCount() - 1) { obsRound++; obsDirty = true; }
                    if (obsRound >= RoundsCount() - 1) obsPlaying = false;
                }
            }
            if (obsDirty) RefreshObserver();
            return;
        }
        if (editMode) { PumpEditor(); return; }
        if (packMode) { PumpPack(); return; }
        if (stageMode) { PumpStage(); return; }
        if (directorMode) { PumpDirector(); return; }
        if (log == null || log.shots == null || log.shots.Length == 0) return;
        float t = Now;
        int idx = ShotIndexAt(t);
        if (idx != curShot)
        {
            curShot = idx;
            for (int i = 0; i < views.Count; i++)
                if (views[i].root.activeSelf != (i == idx)) views[i].root.SetActive(i == idx);
            RefreshFilmChrome(idx);
        }
        if (idx < 0) return;
        var v = views[idx];
        float lt = t - v.shot.t0;
        bool last = idx == views.Count - 1;
        float fadeIn = Mathf.Clamp01(lt / 0.22f);
        float fadeOut = last ? 1f : Mathf.Clamp01((v.shot.dur - lt) / 0.22f);
        v.group.alpha = Mathf.Min(fadeIn, fadeOut);
        if (v.shot.layout == "headline") DriveHeadline(v, lt);
        else if (v.shot.layout == "summary") DriveSummary(v, lt);
        else DriveSpeech(v, idx, lt);
    }

    private void HandleInput()
    {
        bool typing = TypingInField();
        if (Input.GetKeyDown(KeyCode.Escape))
        {
            if (typing) { if (UnityEngine.EventSystems.EventSystem.current != null) UnityEngine.EventSystems.EventSystem.current.SetSelectedGameObject(null); return; }
            Application.Quit();
            return;
        }
        if (!typing)
        {
            if (Input.GetKeyDown(KeyCode.Tab)) SetMode((CurrentViewMode() + 1) % 6);
            if (Input.GetKeyDown(KeyCode.F5)) { if (packMode) PStartRun(); else TryStartSandboxRerun(); }
            if (Input.GetKeyDown(KeyCode.F2)) ReloadSandboxFromDisk();
            for (int i = 0; i < 9 && i < scenarios.Count; i++)
                if (Input.GetKeyDown((KeyCode)((int)KeyCode.Alpha1 + i))) SwitchScenario(i);
            if (!editMode && !packMode)
            {
                if (Input.GetKeyDown(KeyCode.Space))
                {
                    if (obsMode) { obsPlaying = !obsPlaying; obsPlayTimer = 0f; obsDirty = true; }
                    else if (stageMode) { stagePlaying = !stagePlaying; stagePlayTimer = 0f; RefreshStageBadge(); }
                    else if (directorMode) { drPlaying = !drPlaying; drPlayTimer = 0f; drDirty = true; }
                    else filmPaused = !filmPaused;
                }
                if (Input.GetKeyDown(KeyCode.R))
                {
                    if (obsMode) { obsRound = 0; obsPlaying = false; obsDirty = true; }
                    else if (stageMode) StageReset();
                    else if (directorMode) DirectorReset();
                    else { elapsed = 0f; filmPaused = false; curShot = -1; }
                }
                if (directorMode)
                {
                    if (Input.GetKeyDown(KeyCode.LeftArrow)) { drPlaying = false; DirectorSetBeat(drBeat - 1); }
                    if (Input.GetKeyDown(KeyCode.RightArrow)) { drPlaying = false; DirectorSetBeat(drBeat + 1); }
                    if (Input.GetKeyDown(KeyCode.W) || Input.GetKeyDown(KeyCode.UpArrow)) DirectorCycleOption(-1);
                    if (Input.GetKeyDown(KeyCode.S) || Input.GetKeyDown(KeyCode.DownArrow)) DirectorCycleOption(1);
                }
                else if (obsMode)
                {
                    if (Input.GetKeyDown(KeyCode.LeftArrow)) { obsPlaying = false; SetObsRound(obsRound - 1); }
                    if (Input.GetKeyDown(KeyCode.RightArrow)) { obsPlaying = false; SetObsRound(obsRound + 1); }
                    if (Input.GetKeyDown(KeyCode.W) || Input.GetKeyDown(KeyCode.UpArrow)) CycleAgent(-1);
                    if (Input.GetKeyDown(KeyCode.S) || Input.GetKeyDown(KeyCode.DownArrow)) CycleAgent(1);
                }
                else if (stageMode)
                {
                    if (Input.GetKeyDown(KeyCode.LeftArrow)) { stagePlaying = false; StageSetRound(stageRound - 1); }
                    if (Input.GetKeyDown(KeyCode.RightArrow)) { stagePlaying = false; StageSetRound(stageRound + 1); }
                    if (Input.GetKeyDown(KeyCode.W) || Input.GetKeyDown(KeyCode.UpArrow)) StageCycleVenue(-1);
                    if (Input.GetKeyDown(KeyCode.S) || Input.GetKeyDown(KeyCode.DownArrow)) StageCycleVenue(1);
                }
                else
                {
                    if (Input.GetKeyDown(KeyCode.LeftArrow) && views.Count > 0) JumpShot(ShotIndexAt(Now) - 1);
                    if (Input.GetKeyDown(KeyCode.RightArrow) && views.Count > 0) JumpShot(ShotIndexAt(Now) + 1);
                }
            }
        }
        if (editMode) UpdateEditorInput();
        if (Input.GetMouseButtonDown(0)) HandleClick(Input.mousePosition);
    }

    private void HandleClick(Vector2 sp)
    {
        for (int i = 0; i < tabRts.Count; i++)
            if (RectTransformUtility.RectangleContainsScreenPoint(tabRts[i], sp, null)) { SwitchScenario(i); return; }
        if (RectTransformUtility.RectangleContainsScreenPoint(filmBtnRt, sp, null)) { SetMode(0); return; }
        if (RectTransformUtility.RectangleContainsScreenPoint(obsBtnRt, sp, null)) { SetMode(1); return; }
        if (editBtnRt != null && RectTransformUtility.RectangleContainsScreenPoint(editBtnRt, sp, null)) { SetMode(2); return; }
        if (packBtnRt != null && RectTransformUtility.RectangleContainsScreenPoint(packBtnRt, sp, null)) { SetMode(3); return; }
        if (stageBtnRt != null && RectTransformUtility.RectangleContainsScreenPoint(stageBtnRt, sp, null)) { SetMode(4); return; }
        if (directorBtnRt != null && RectTransformUtility.RectangleContainsScreenPoint(directorBtnRt, sp, null)) { SetMode(5); return; }
        if (rerunBtnRt != null && RectTransformUtility.RectangleContainsScreenPoint(rerunBtnRt, sp, null)) { TryStartSandboxRerun(); return; }
        if (editMode) { HandleEditorClick(sp); return; }
        if (packMode) { HandleEditorClick(sp); return; }
        if (stageMode) { if (HandleStageClick(sp)) return; }
        if (directorMode) { if (HandleDirectorClick(sp)) return; }
        if (obsMode)
        {
            for (int i = 0; i < rosterCells.Count; i++)
                if (RectTransformUtility.RectangleContainsScreenPoint(rosterCells[i].rt, sp, null)) { SelectAgent(rosterCells[i].id); return; }
            for (int i = 0; i < delivRows.Length; i++)
            {
                var row = delivRows[i];
                if (row.root.activeSelf && !string.IsNullOrEmpty(row.agent)
                    && RectTransformUtility.RectangleContainsScreenPoint(row.rt, sp, null)) { SelectAgent(row.agent); return; }
            }
        }
        if (railStripRt != null)
        {
            Vector2 local;
            if (RectTransformUtility.ScreenPointToLocalPointInRectangle(railStripRt, sp, null, out local)
                && local.x >= -530f && local.x <= 530f && local.y >= -29f && local.y <= 29f)
            {
                int ri = Mathf.RoundToInt((local.x - RailX0()) / 32f);
                if (ri >= 0 && ri < Mathf.Min(RoundsCount(), 30))
                {
                    if (obsMode) { obsPlaying = false; SetObsRound(ri); }
                    else if (stageMode) { stagePlaying = false; StageSetRound(ri); }
                    else JumpToRoundShot(ri);
                }
            }
        }
    }

    private int ShotIndexAt(float t)
    {
        if (t >= total) return views.Count - 1;
        for (int i = 0; i < views.Count; i++)
        {
            float t0 = views[i].shot.t0;
            if (t >= t0 && t < t0 + views[i].shot.dur) return i;
        }
        return 0;
    }

    // ---- data ---------------------------------------------------------------------------

    private void LoadData()
    {
        var demoPath = Path.Combine(Application.streamingAssetsPath, "demo_data.json");
        if (File.Exists(demoPath))
        {
            data = JsonUtility.FromJson<DemoData>(File.ReadAllText(demoPath));
            if (data != null && data.arms != null)
            {
                foreach (var arm in data.arms)
                    if (arm != null && arm.name == "treatment") armTreatment = arm;
            }
        }
        string scnDir = Path.Combine(Application.streamingAssetsPath, "scenarios");
        if (Directory.Exists(scnDir))
        {
            foreach (var f in Directory.GetFiles(scnDir, "scenario_*.json"))
            {
                LogData d = null;
                try { d = JsonUtility.FromJson<LogData>(File.ReadAllText(f)); }
                catch (Exception) { d = null; }
                if (d == null || d.meta == null) continue;
                if (string.IsNullOrEmpty(d.meta.scenarioId)) d.meta.scenarioId = Path.GetFileNameWithoutExtension(f);
                var s = MakeScenario(d);
                s.sourceRel = "unity_viewer/Assets/StreamingAssets/scenarios/" + Path.GetFileName(f);
                libraryScenarios.Add(s);
            }
        }
        if (libraryScenarios.Count == 0)
        {
            // legacy single-film fallback: log_driven.json + demo_data.json
            var logPath = Path.Combine(Application.streamingAssetsPath, "log_driven.json");
            if (File.Exists(logPath))
            {
                var d = JsonUtility.FromJson<LogData>(File.ReadAllText(logPath));
                if (d != null && d.meta != null)
                {
                    d.meta.scenarioId = "log_driven";
                    d.meta.order = 1;
                    if (string.IsNullOrEmpty(d.meta.shortName)) d.meta.shortName = d.meta.arm;
                    if (armTreatment != null)
                    {
                        if (d.rounds == null || d.rounds.Length == 0) d.rounds = armTreatment.rounds;
                        if (d.meta.t50 == 0) d.meta.t50 = Mathf.RoundToInt(armTreatment.t50);
                    }
                    libraryScenarios.Add(MakeScenario(d));
                }
            }
        }
    }

    private static string FindRepoRoot()
    {
        var starts = new[] { Application.dataPath, Directory.GetCurrentDirectory() };
        foreach (var start in starts)
        {
            if (string.IsNullOrEmpty(start)) continue;
            var dir = new DirectoryInfo(start);
            for (int i = 0; i < 7 && dir != null; i++, dir = dir.Parent)
                if (File.Exists(Path.Combine(dir.FullName, "scripts", "sandbox_runner.py"))) return dir.FullName;
        }
        return null;
    }

    private void LoadSandboxScenarios()
    {
        sandboxScenarios.Clear();
        if (string.IsNullOrEmpty(sandboxRepo)) return;
        string dir = Path.Combine(sandboxRepo, "runs", "sandbox");
        if (!Directory.Exists(dir)) return;
        foreach (var f in Directory.GetFiles(dir, "scenario_*.json"))
        {
            LogData d = null;
            try { d = JsonUtility.FromJson<LogData>(File.ReadAllText(f)); }
            catch (Exception) { d = null; }
            if (d == null || d.meta == null) continue;
            if (string.IsNullOrEmpty(d.meta.scenarioId)) d.meta.scenarioId = Path.GetFileNameWithoutExtension(f);
            var s = MakeScenario(d);
            s.fromSandbox = true;
            s.sourceRel = "runs/sandbox/" + Path.GetFileName(f);
            sandboxScenarios.Add(s);
        }
    }

    private void CombineScenarios()
    {
        scenarios.Clear();
        scenarios.AddRange(libraryScenarios);
        scenarios.AddRange(sandboxScenarios);
        scenarios.Sort((a, b) =>
        {
            int c = a.log.meta.order.CompareTo(b.log.meta.order);
            return c != 0 ? c : string.CompareOrdinal(a.log.meta.scenarioId, b.log.meta.scenarioId);
        });
    }

    private int ScenarioIndexById(string id)
    {
        if (string.IsNullOrEmpty(id)) return -1;
        for (int i = 0; i < scenarios.Count; i++)
            if (scenarios[i].log.meta.scenarioId == id) return i;
        return -1;
    }

    private string LogScenarioId()
    {
        return log != null && log.meta != null ? log.meta.scenarioId : null;
    }

    private static Scenario MakeScenario(LogData d)
    {
        var s = new Scenario();
        s.log = d;
        if (d.events != null)
            foreach (var e in d.events) if (e != null && !string.IsNullOrEmpty(e.event_id)) s.events[e.event_id] = e;
        if (d.messages != null)
            foreach (var m in d.messages) if (m != null && !string.IsNullOrEmpty(m.message_id)) s.messages[m.message_id] = m;
        return s;
    }

    private DemoRound[] Rounds()
    {
        if (log != null && log.rounds != null && log.rounds.Length > 0) return log.rounds;
        if (armTreatment != null) return armTreatment.rounds;
        return null;
    }

    private int RoundsCount()
    {
        var r = Rounds();
        return r == null ? 0 : r.Length;
    }

    private static DemoRound RoundAtIndex(DemoRound[] rounds, int index)
    {
        if (rounds == null || rounds.Length == 0) return null;
        return rounds[Mathf.Clamp(index, 0, rounds.Length - 1)];
    }

    private DemoRound ScenarioRound(int idx)
    {
        return RoundAtIndex(Rounds(), idx);
    }

    private static float GroupMean(DemoRound round, string gid)
    {
        if (round == null || round.agents == null) return 0f;
        float sum = 0f;
        int n = 0;
        foreach (var a in round.agents)
        {
            if (a.group_id != gid) continue;
            sum += a.belief;
            n++;
        }
        return n > 0 ? sum / n : 0f;
    }

    private static float OverallMean(DemoRound round)
    {
        if (round == null || round.agents == null || round.agents.Length == 0) return 0f;
        float sum = 0f;
        foreach (var a in round.agents) sum += a.belief;
        return sum / round.agents.Length;
    }

    private static DemoAgentState AgentAt(DemoRound round, string id)
    {
        if (round == null || round.agents == null) return null;
        foreach (var a in round.agents)
            if (a.id == id) return a;
        return null;
    }

    private static string OpinionLine(float mean)
    {
        if (mean >= 0.75f) return "多数已认定属实";
        if (mean >= 0.6f) return "倾向相信传闻";
        if (mean >= 0.45f) return "观望 · 两说并存";
        if (mean >= 0.3f) return "半信半疑";
        return "基本不采信";
    }

    private static string F2(float v) { return v.ToString("0.00", CultureInfo.InvariantCulture); }
    private static string F3(float v) { return v.ToString("0.000", CultureInfo.InvariantCulture); }
    private static string Signed3(float v) { return v.ToString("+0.000;-0.000;+0.000", CultureInfo.InvariantCulture); }
    private static string Pct(float v) { return Mathf.RoundToInt(v * 100f) + "%"; }

    private static string GroupOf(string id)
    {
        if (string.IsNullOrEmpty(id) || id.Length < 2 || id[1] != '-') return "";
        return id.Substring(0, 1);
    }

    private static int IdNum(string id)
    {
        if (string.IsNullOrEmpty(id)) return 0;
        int p = id.IndexOf('-');
        int n;
        if (p >= 0 && int.TryParse(id.Substring(p + 1), NumberStyles.Integer, CultureInfo.InvariantCulture, out n)) return n;
        return 0;
    }

    private static void ApplyMetaLabels(LogMeta meta)
    {
        GroupLabels = (string[])DefaultGroupLabels.Clone();
        BehaviorLabels = new Dictionary<string, string>(DefaultBehaviorLabels);
        RoleLabels = new Dictionary<string, string>(DefaultRoleLabels);
        EventLabels = new Dictionary<string, string>(DefaultEventLabels);
        RoleFallbackLabel = DefaultRoleFallback;
        DisabledMetricLabel = DefaultDisabledMetric;
        var lab = meta != null ? meta.labels : null;
        if (lab == null) return;
        if (lab.groups != null)
            foreach (var it in lab.groups)
            {
                if (it == null || string.IsNullOrEmpty(it.id) || string.IsNullOrEmpty(it.label)) continue;
                int gi = Array.IndexOf(GroupIds, it.id);
                if (gi >= 0) GroupLabels[gi] = it.label;
            }
        if (lab.roles != null)
            foreach (var it in lab.roles)
                if (it != null && !string.IsNullOrEmpty(it.id) && !string.IsNullOrEmpty(it.label)) RoleLabels[it.id] = it.label;
        if (lab.behaviors != null)
            foreach (var it in lab.behaviors)
                if (it != null && !string.IsNullOrEmpty(it.id) && !string.IsNullOrEmpty(it.label)) BehaviorLabels[it.id] = it.label;
        if (lab.events != null)
            foreach (var it in lab.events)
                if (it != null && !string.IsNullOrEmpty(it.id) && !string.IsNullOrEmpty(it.label)) EventLabels[it.id] = it.label;
        if (!string.IsNullOrEmpty(lab.roleFallback)) RoleFallbackLabel = lab.roleFallback;
        if (!string.IsNullOrEmpty(lab.disabledMetric)) DisabledMetricLabel = lab.disabledMetric;
    }

    private static string EventLabel(string id, string fallback = null)
    {
        if (string.IsNullOrEmpty(id)) return "";
        string label;
        if (EventLabels.TryGetValue(id, out label)) return label;
        return string.IsNullOrEmpty(fallback) ? id : fallback;
    }

    // Display name for anyone who sends a message: outlet label for media accounts, "科技记者1号" for people.
    private string AgentName(string id)
    {
        if (string.IsNullOrEmpty(id)) return "";
        if (log != null && log.meta != null && log.meta.outlets != null)
            foreach (var o in log.meta.outlets)
                if (o != null && o.id == id) return string.IsNullOrEmpty(o.label) ? id : o.label;
        return PersonShort(id);
    }

    private static string SeatLabel(string id)
    {
        if (string.IsNullOrEmpty(id)) return "";
        int dash = id.IndexOf('-');
        return dash > 0 && dash < id.Length - 1 ? id.Substring(dash + 1) + "号" : id;
    }

    // Drop the role caption when the display name already starts with it ("科技记者1号" · "科技记者").
    private static string RoleUnlessInName(string name, string role)
    {
        if (string.IsNullOrEmpty(role)) return "";
        if (!string.IsNullOrEmpty(name) && name.Length > role.Length && name.StartsWith(role, StringComparison.Ordinal)) return "";
        return role;
    }

    // Plain-Chinese wording for the fixed expression / visibility / channel / stance enums.
    private static string KindLabel(string k)
    {
        switch (k)
        {
            case "media": return "公开报道";
            case "speech": return "公开发言";
            case "rumor": return "私下转述";
            case "question": return "私下请教";
            case "debunk": return "辟谣说明";
            case "announcement": return "正式公告";
            case "action": return "个人行为";
            case "comment": return "公开评论";
            case "report": return "调查报道";
            case "takedown": return "平台处理";
            case "post": return "公开帖子";
            case "news": return "新闻报道";
            case "prebunk": return "预先辟谣";
        }
        return string.IsNullOrEmpty(k) ? "—" : k;
    }

    private static string VisibilityLabel(string v)
    {
        switch (v)
        {
            case "public": return "公开";
            case "post": return "公开";
            case "private": return "私下";
            case "media": return "媒体";
        }
        return string.IsNullOrEmpty(v) ? "—" : v;
    }

    private static string ChannelLabel(string c)
    {
        switch (c)
        {
            case "media": return "媒体发布";
            case "independent": return "独立机构发布";
            case "company": return "公司公告";
            case "public": return "公开动态";
            case "private": return "私聊";
            case "dm": return "私聊";
            case "network": return "私下群聊";
            case "feed": return "信息流";
            case "broadcast": return "群发";
        }
        return string.IsNullOrEmpty(c) ? "—" : c;
    }

    private static string SdqcLabel(string q)
    {
        switch (q)
        {
            case "Support": return "支持";
            case "Deny": return "否认";
            case "Query": return "求证";
            case "Comment": return "评论";
        }
        return string.IsNullOrEmpty(q) ? "—" : q;
    }

    private static string BehaviorLabel(string b)
    {
        if (string.IsNullOrEmpty(b)) return "—";
        string label;
        return BehaviorLabels.TryGetValue(b, out label) ? label : b;
    }

    private static Color BehaviorColor(string b)
    {
        switch (b)
        {
            case "disabled": return new Color(0.20f, 0.50f, 0.34f, 1f);
            case "feature_on": return new Color(0.29f, 0.56f, 0.85f, 1f);
            case "stay": return new Color(0.55f, 0.42f, 0.24f, 1f);
        }
        return new Color(0.42f, 0.29f, 0.16f, 1f);
    }

    private static string RoleLabel(string r)
    {
        if (string.IsNullOrEmpty(r)) return "";
        string label;
        if (RoleLabels.TryGetValue(r, out label)) return label;
        return string.IsNullOrEmpty(RoleFallbackLabel) ? r : RoleFallbackLabel;
    }

    // ---- build helpers ------------------------------------------------------------------

    private Sprite MakeWhite()
    {
        var tex = new Texture2D(1, 1);
        tex.SetPixel(0, 0, Color.white);
        tex.Apply();
        return Sprite.Create(tex, new Rect(0, 0, 1, 1), new Vector2(0.5f, 0.5f), 1f);
    }

    private Image ImageNode(Transform parent, string name, Sprite sprite, Color color, Vector2 pivot, Vector2 pos, Vector2 size)
    {
        var go = new GameObject(name);
        go.transform.SetParent(parent, false);
        var img = go.AddComponent<Image>();
        img.sprite = sprite;
        img.color = color;
        img.raycastTarget = false;
        var rt = go.GetComponent<RectTransform>();
        rt.anchorMin = rt.anchorMax = new Vector2(0.5f, 0.5f);
        rt.pivot = pivot;
        rt.anchoredPosition = pos;
        rt.sizeDelta = size;
        return img;
    }

    private Text TextNode(Transform parent, string name, string text, int size, Color color, TextAnchor align,
        Vector2 pivot, Vector2 pos, Vector2 rect, bool allowOutline = true)
    {
        var go = new GameObject(name);
        go.transform.SetParent(parent, false);
        var t = go.AddComponent<Text>();
        t.font = font; t.text = text; t.fontSize = size; t.color = color; t.alignment = align;
        t.fontStyle = FontStyle.Bold;
        t.horizontalOverflow = HorizontalWrapMode.Wrap;
        t.verticalOverflow = VerticalWrapMode.Overflow;
        t.raycastTarget = false;
        // A 1.2px dark offset on a 20px bold CJK glyph fuses with the stroke; only big or light text wants the shadow.
        if (allowOutline && (size > 26 || color.r > 0.35f || color.g > 0.35f || color.b > 0.35f))
        {
            var outline = go.AddComponent<Outline>();
            outline.effectColor = new Color(0.07f, 0.055f, 0.04f, 1f);
            outline.effectDistance = new Vector2(1.2f, -1.2f);
            outline.useGraphicAlpha = true;
        }
        var rt = go.GetComponent<RectTransform>();
        rt.anchorMin = rt.anchorMax = new Vector2(0.5f, 0.5f);
        rt.pivot = pivot;
        rt.anchoredPosition = pos;
        rt.sizeDelta = rect;
        return t;
    }

    private Image Box(Transform parent, Vector2 pos, Vector2 size, Color color)
    {
        return ImageNode(parent, "box", white, color, new Vector2(0.5f, 0.5f), pos, size);
    }

    private GameObject Panel(Transform parent, string name, Color color, Vector2 pos, Vector2 size)
    {
        return ImageNode(parent, name, white, color, new Vector2(0.5f, 0.5f), pos, size).gameObject;
    }

    // Top-left anchored placement in the 1920x1080 reference canvas (x right, y down from the top).
    private GameObject PanelAtTL(Transform parent, string name, Color color, float x, float y, float w, float h)
    {
        var go = new GameObject(name);
        go.transform.SetParent(parent, false);
        var img = go.AddComponent<Image>();
        img.sprite = white; img.color = color; img.raycastTarget = false;
        var rt = go.GetComponent<RectTransform>();
        rt.anchorMin = rt.anchorMax = new Vector2(0f, 1f);
        rt.pivot = new Vector2(0f, 1f);
        rt.anchoredPosition = new Vector2(x, -y);
        rt.sizeDelta = new Vector2(w, h);
        return go;
    }

    private Text TextAtTL(Transform parent, string name, string text, int size, Color color, TextAnchor align,
        float x, float y, float w, float h, bool allowOutline = false)
    {
        var go = new GameObject(name);
        go.transform.SetParent(parent, false);
        var t = go.AddComponent<Text>();
        t.font = font; t.text = text; t.fontSize = size; t.color = color; t.alignment = align;
        t.fontStyle = FontStyle.Bold;
        t.horizontalOverflow = HorizontalWrapMode.Wrap;
        t.verticalOverflow = VerticalWrapMode.Overflow;
        t.raycastTarget = false;
        if (allowOutline)
        {
            var outline = go.AddComponent<Outline>();
            outline.effectColor = new Color(0.07f, 0.055f, 0.04f, 1f);
            outline.effectDistance = new Vector2(1.2f, -1.2f);
            outline.useGraphicAlpha = true;
        }
        var rt = go.GetComponent<RectTransform>();
        rt.anchorMin = rt.anchorMax = new Vector2(0f, 1f);
        rt.pivot = new Vector2(0f, 1f);
        rt.anchoredPosition = new Vector2(x, -y);
        rt.sizeDelta = new Vector2(w, h);
        return t;
    }

    private Sprite CloseupSprite(string group)
    {
        var tex = Resources.Load<Texture2D>("Demo/closeup_" + group);
        if (tex == null) tex = Resources.Load<Texture2D>("Demo/portrait_" + group);
        if (tex == null) return null;
        return Sprite.Create(tex, new Rect(0, 0, tex.width, tex.height), new Vector2(0.5f, 0.5f), 32f);
    }

    private static Color BandTint(Color c)
    {
        return Color.Lerp(c, new Color(0.30f, 0.19f, 0.12f, 1f), 0.34f);
    }

    private static Color GroupColor(string gid)
    {
        int i = Array.IndexOf(GroupIds, gid);
        return i >= 0 ? GroupColors[i] : new Color(0.42f, 0.29f, 0.16f, 1f);
    }

    private static string GroupLabel(string gid)
    {
        int i = Array.IndexOf(GroupIds, gid);
        return i >= 0 ? GroupLabels[i] : gid;
    }

    private static Color AttitudeFill(string attitude)
    {
        switch (attitude)
        {
            case "审慎": return new Color(0.20f, 0.50f, 0.34f, 1f);
            case "兴奋": return new Color(0.85f, 0.40f, 0.20f, 1f);
            case "不安": return new Color(0.80f, 0.54f, 0.12f, 1f);
            case "追问": return new Color(0.68f, 0.27f, 0.38f, 1f);
            case "克制": return new Color(0.62f, 0.48f, 0.13f, 1f);
            case "笃定": return new Color(0.70f, 0.22f, 0.18f, 1f);
            case "戒备": return new Color(0.55f, 0.36f, 0.14f, 1f);
            case "质疑": return new Color(0.20f, 0.42f, 0.68f, 1f);
            case "无奈": return new Color(0.36f, 0.47f, 0.30f, 1f);
            case "期待": return new Color(0.18f, 0.52f, 0.46f, 1f);
            case "怀疑": return new Color(0.42f, 0.34f, 0.64f, 1f);
            case "支持": return new Color(0.70f, 0.22f, 0.18f, 1f);
            case "否认": return new Color(0.20f, 0.42f, 0.68f, 1f);
            case "求证": return new Color(0.68f, 0.27f, 0.38f, 1f);
            case "评论": return new Color(0.62f, 0.48f, 0.13f, 1f);
        }
        return new Color(0.42f, 0.29f, 0.16f, 1f);
    }

    private static float TextWidth(string s, float fontSize)
    {
        float w = 0f;
        for (int i = 0; i < s.Length; i++)
        {
            char c = s[i];
            if (c == '<') { int j = s.IndexOf('>', i); if (j > i) { i = j; continue; } }
            w += c > 0x2000 ? fontSize : fontSize * 0.56f;
        }
        return w;
    }

    private static int LineCount(string s, float fontSize, float width)
    {
        float x = 0f; int lines = 1;
        for (int i = 0; i < s.Length; i++)
        {
            char c = s[i];
            if (c == '<') { int j = s.IndexOf('>', i); if (j > i) { i = j; continue; } }
            float cw = c > 0x2000 ? fontSize : fontSize * 0.56f;
            if (x + cw > width + 0.01f) { lines++; x = 0f; }
            x += cw;
        }
        return lines;
    }

    private static float EaseOut(float p)
    {
        return 1f - (1f - p) * (1f - p);
    }

    private static float EaseOutBack(float p)
    {
        const float c1 = 1.70158f;
        const float c3 = c1 + 1f;
        float q = Mathf.Clamp01(p) - 1f;
        return 1f + c3 * q * q * q + c1 * q * q;
    }

    private static float PopScale(float t)
    {
        if (t <= 0f) return 0.72f;
        if (t < 0.13f) return Mathf.Lerp(0.72f, 1.07f, EaseOut(t / 0.13f));
        if (t < 0.24f) return Mathf.Lerp(1.07f, 1f, EaseOut((t - 0.13f) / 0.11f));
        return 1f;
    }

    // ---- chrome -------------------------------------------------------------------------

    private void BuildAll()
    {
        white = MakeWhite();
        font = Resources.Load<Font>("Demo/NotoSansSC-VF");
        if (font == null) font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
        var go = new GameObject("Canvas");
        canvas = go.AddComponent<Canvas>();
        canvas.renderMode = RenderMode.ScreenSpaceOverlay;
        var scaler = go.AddComponent<CanvasScaler>();
        scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        scaler.referenceResolution = new Vector2(1920f, 1080f);
        scaler.matchWidthOrHeight = 0.5f;
        go.AddComponent<GraphicRaycaster>();
        EnsureEventSystem();

        ImageNode(canvas.transform, "BG", white, Paper, new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(2400, 1440));

        BuildTitle();
        BuildStrip();
        BuildRail();
        BuildObserver();
        BuildEditRoot();
        BuildPackRoot();
        BuildStageRoot();
        BuildDirectorRoot();
        BuildFoot();
        // Film shots and the observer share one full-canvas slot layer (only one is active at a time).
        var sr = new GameObject("ShotsRoot");
        sr.transform.SetParent(canvas.transform, false);
        var srt = sr.AddComponent<RectTransform>();
        srt.anchorMin = Vector2.zero; srt.anchorMax = Vector2.one; srt.offsetMin = Vector2.zero; srt.offsetMax = Vector2.zero;
        shotsRootT = sr.transform;

        if (scenarios.Count > 0) ActivateScenario(0);
        RefreshTabs();
    }

    private void BuildTitle()
    {
        // The capture window is 16:10, so the visible canvas is ~1780 wide while the reference is
        // 1920: chrome stays inside x = 105 .. 1815 (left/right margin 105) to survive both ratios.
        var plate = PanelAtTL(canvas.transform, "TitlePlate", DarkPlate, 105f, 82f, 330f, 64f);
        var title = TextAtTL(plate.transform, "Title", "引擎场景 · 观测台", 30, GoldLight, TextAnchor.MiddleLeft, 18f, 5f, 312f, 54f, true);
        title.horizontalOverflow = HorizontalWrapMode.Overflow;
        titleText = title;

        BuildTabs();
        BuildModeButtons();

        descText = TextAtTL(canvas.transform, "DescLine", "", 17, new Color(0.22f, 0.17f, 0.12f, 1f), TextAnchor.MiddleLeft, 105f, 150f, 1200f, 24f);
        descText.horizontalOverflow = HorizontalWrapMode.Overflow;
        statsText = TextAtTL(canvas.transform, "StatsLine", "", 15, MutedInk, TextAnchor.MiddleLeft, 105f, 177f, 1200f, 22f);
        statsText.horizontalOverflow = HorizontalWrapMode.Overflow;

        var badge = PanelAtTL(canvas.transform, "ShotBadge", Parchment, 1315f, 152f, 500f, 44f);
        var edge = badge.AddComponent<Outline>();
        edge.effectColor = Brown;
        edge.effectDistance = new Vector2(2f, -2f);
        edge.useGraphicAlpha = true;
        statusBadgeText = TextAtTL(badge.transform, "BadgeText", "", 17, Ink, TextAnchor.MiddleRight, 14f, 9f, 472f, 26f);
        statusBadgeText.horizontalOverflow = HorizontalWrapMode.Overflow;

        // Sandbox job banner: overlays the desc/stats rows only while a background re-run is
        // starting, running, or has just landed. Created last so it sits above those texts.
        sandboxBanner = PanelAtTL(canvas.transform, "SandboxBanner", DarkPlate, 105f, 148f, 1200f, 54f);
        var sbEdge = sandboxBanner.AddComponent<Outline>();
        sbEdge.effectColor = GoldActive;
        sbEdge.effectDistance = new Vector2(2f, -2f);
        sbEdge.useGraphicAlpha = true;
        sandboxBannerImg = sandboxBanner.GetComponent<Image>();
        sandboxBannerText = TextAtTL(sandboxBanner.transform, "Text", "", 17, GoldLight, TextAnchor.MiddleLeft, 18f, 10f, 1164f, 34f);
        sandboxBannerText.horizontalOverflow = HorizontalWrapMode.Overflow;
        sandboxBanner.SetActive(false);
    }

    private void BuildTabs()
    {
        for (int i = 0; i < tabGos.Count; i++) if (tabGos[i] != null) { tabGos[i].SetActive(false); Destroy(tabGos[i]); }
        tabGos.Clear();
        tabBg.Clear();
        tabText.Clear();
        tabRts.Clear();
        int n = scenarios.Count;
        if (n == 0) return;
        float x0 = 441f, xEnd = 1492f, gap = 5f;
        float w = Mathf.Min(146f, (xEnd - x0 - gap * (n - 1)) / n);
        for (int i = 0; i < n; i++)
        {
            var m = scenarios[i].log.meta;
            var tab = PanelAtTL(canvas.transform, "Tab" + i, Parchment, x0 + i * (w + gap), 88f, w, 52f);
            var edge = tab.AddComponent<Outline>();
            edge.effectColor = Brown;
            edge.effectDistance = new Vector2(2f, -2f);
            edge.useGraphicAlpha = true;
            string label = (i + 1) + " " + (string.IsNullOrEmpty(m.shortName) ? m.arm : m.shortName);
            int fs = 16;
            if (TextWidth(label, fs) > w - 6f) fs = 13;
            if (TextWidth(label, fs) > w - 6f) fs = 11;
            if (TextWidth(label, fs) > w - 6f)
            {
                while (label.Length > 2 && TextWidth(label + "…", fs) > w - 6f) label = label.Substring(0, label.Length - 1);
                label += "…";
            }
            var t = TextAtTL(tab.transform, "Label", label, fs, MutedInk, TextAnchor.MiddleCenter, 0f, 4f, w, 44f);
            t.horizontalOverflow = HorizontalWrapMode.Overflow;
            tabBg.Add(tab.GetComponent<Image>());
            tabText.Add(t);
            tabRts.Add((RectTransform)tab.transform);
            tabGos.Add(tab);
        }
    }

    private void BuildModeButtons()
    {
        filmBtnImg = MakeModeButton("ModeFilm", "回放", 1497f, out filmBtnRt, out filmBtnText);
        obsBtnImg = MakeModeButton("ModeObs", "观测", 1542.3f, out obsBtnRt, out obsBtnText);
        editBtnImg = MakeModeButton("ModeEdit", "编辑", 1587.6f, out editBtnRt, out editBtnText);
        packBtnImg = MakeModeButton("ModePack", "剧本", 1632.9f, out packBtnRt, out packBtnText);
        stageBtnImg = MakeModeButton("ModeStage", "场景", 1678.2f, out stageBtnRt, out stageBtnText);
        directorBtnImg = MakeModeButton("ModeDirector", "导演", 1723.5f, out directorBtnRt, out directorBtnText);
        rerunBtnImg = MakeModeButton("ModeRerun", "重跑", 1768.8f, out rerunBtnRt, out rerunBtnText);
    }

    private Image MakeModeButton(string name, string label, float x, out RectTransform rt, out Text text)
    {
        const float bw = 41f;
        var p = PanelAtTL(canvas.transform, name, Parchment, x, 88f, bw, 52f);
        var e = p.AddComponent<Outline>(); e.effectColor = Brown; e.effectDistance = new Vector2(2f, -2f); e.useGraphicAlpha = true;
        rt = (RectTransform)p.transform;
        text = TextAtTL(p.transform, "Label", label, 16, MutedInk, TextAnchor.MiddleCenter, 0f, 4f, bw, 44f);
        text.horizontalOverflow = HorizontalWrapMode.Overflow;
        return p.GetComponent<Image>();
    }

    private void BuildFoot()
    {
        provTextC = TextNode(canvas.transform, "Provenance", "", 15, MutedInk, TextAnchor.MiddleCenter,
            new Vector2(0.5f, 0.5f), new Vector2(0f, -488f), new Vector2(1680f, 24f), false);
        provTextC.horizontalOverflow = HorizontalWrapMode.Overflow;
        var hint = TextNode(canvas.transform, "Hint",
            "1–9 场景 · Tab 切换 回放/观测/编辑/剧本/场景/导演 · ←/→ 轮次或镜头或幕 · W/S 换人/场馆/选项 · 空格 自动 · R 重置 · F5 重跑 / 试跑 · F2 刷新页签 · 点击页签 / 名册 / 时间轴 / 动态行",
            14, new Color(0.36f, 0.31f, 0.26f, 0.95f), TextAnchor.MiddleCenter,
            new Vector2(0.5f, 0.5f), new Vector2(0f, -508f), new Vector2(1680f, 20f), false);
        hint.horizontalOverflow = HorizontalWrapMode.Overflow;
    }

    private void BuildStrip()
    {
        for (int i = 0; i < 5; i++)
        {
            // Same 334x44 chip geometry as the director's cut: y 509 sits clear of content below
            // and inside the 16:9 safe area (top 540).
            var chip = Panel(canvas.transform, "Chip" + i, Parchment, new Vector2(-688f + i * 344f, 509f), new Vector2(334, 44));
            var edge = chip.AddComponent<Outline>();
            edge.effectColor = Brown;
            edge.effectDistance = new Vector2(2f, -2f);
            edge.useGraphicAlpha = true;
            Box(chip.transform, new Vector2(-152, 0), new Vector2(6, 36), GroupColors[i]);
            stripLabels[i] = TextNode(chip.transform, "Label" + i, GroupIds[i] + " " + GroupLabels[i], 16, Ink, TextAnchor.MiddleLeft,
                new Vector2(0.5f, 0.5f), new Vector2(-45, 9), new Vector2(190, 22), false);
            stripValues[i] = TextNode(chip.transform, "Value" + i, "", 18, Ink, TextAnchor.MiddleRight,
                new Vector2(0.5f, 0.5f), new Vector2(120, 9), new Vector2(70, 24), false);
            Panel(chip.transform, "Track" + i, new Color(0.84f, 0.85f, 0.86f, 1f), new Vector2(-97, -12), new Vector2(110, 9));
            stripFills[i] = ImageNode(chip.transform, "Fill" + i, white, GroupColors[i], new Vector2(0.5f, 0.5f), new Vector2(-152, -12), new Vector2(0, 9));
            stripOpinions[i] = TextNode(chip.transform, "Opinion" + i, "", 14, Ink, TextAnchor.MiddleLeft,
                new Vector2(0.5f, 0.5f), new Vector2(85, -11.5f), new Vector2(150, 22), false);
        }
    }

    private void RefreshStrip(int roundIdx)
    {
        var r = ScenarioRound(roundIdx);
        if (r == null) return;
        for (int i = 0; i < 5; i++)
        {
            float v = GroupMean(r, GroupIds[i]);
            stripValues[i].text = Mathf.RoundToInt(v * 100f) + "%";
            stripOpinions[i].text = OpinionLine(v);
            float w = 110f * Mathf.Clamp01(v);
            stripFills[i].rectTransform.sizeDelta = new Vector2(w, 9f);
            stripFills[i].rectTransform.anchoredPosition = new Vector2(-152f + w * 0.5f, -12f);
        }
    }

    private void BuildRail()
    {
        // 30 round ticks along the bottom; ticks before the current round are steel blue, the current
        // round is gold, and rounds that own a shot carry a brown diamond marker above the tick.
        var strip = Panel(canvas.transform, "RailStrip", Parchment, new Vector2(0f, -432f), new Vector2(1124f, 58f));
        var edge = strip.AddComponent<Outline>();
        edge.effectColor = Brown;
        edge.effectDistance = new Vector2(2f, -2f);
        edge.useGraphicAlpha = true;
        railStripT = strip.transform;
        railStripRt = (RectTransform)strip.transform;
        int n = 30;
        for (int i = 0; i < n; i++)
        {
            railTicks[i] = Box(strip.transform, new Vector2(-464f + i * 32f, 0f), new Vector2(22f, 14f), new Color(0.88f, 0.85f, 0.79f, 1f));
        }
        railStartText = TextNode(strip.transform, "R1", "第1轮", 14, MutedInk, TextAnchor.MiddleLeft,
            new Vector2(0.5f, 0.5f), new Vector2(-497f, 0f), new Vector2(44f, 22f), false);
        railEndText = TextNode(strip.transform, "R30", "第30轮", 14, MutedInk, TextAnchor.MiddleRight,
            new Vector2(0.5f, 0.5f), new Vector2(499f, 0f), new Vector2(56f, 22f), false);
    }

    // First tick x for the current scenario's round count (ticks are centred in the strip).
    private float RailX0()
    {
        int n = Mathf.Clamp(RoundsCount(), 1, railTicks.Length);
        return -((n - 1) * 32f) * 0.5f;
    }

    private void RebuildRailMarkers()
    {
        if (railStripT != null)
            for (int i = railStripT.childCount - 1; i >= 0; i--)
            {
                var ch = railStripT.GetChild(i);
                if (ch.name == "Marker") Destroy(ch.gameObject);
            }
        railMarkers.Clear();
        railMarkerRounds.Clear();
        if (log == null || log.shots == null) return;
        int n = Mathf.Min(RoundsCount(), 30);
        float x0 = RailX0();
        var seen = new HashSet<int>();
        foreach (var s in log.shots)
        {
            if (s == null || s.round_index < 0 || s.round_index >= n || !seen.Add(s.round_index)) continue;
            var m = Box(railStripT, new Vector2(x0 + s.round_index * 32f, 16f), new Vector2(8f, 8f), Brown);
            m.gameObject.name = "Marker";
            m.rectTransform.localRotation = Quaternion.Euler(0f, 0f, 45f);
            railMarkers.Add(m);
            railMarkerRounds.Add(s.round_index);
        }
    }

    private void RefreshRail(int curRoundIdx)
    {
        int n = Mathf.Clamp(RoundsCount(), 1, railTicks.Length);
        float x0 = RailX0();
        for (int i = 0; i < railTicks.Length; i++)
        {
            if (railTicks[i] == null) continue;
            bool on = i < n;
            if (railTicks[i].gameObject.activeSelf != on) railTicks[i].gameObject.SetActive(on);
            if (!on) continue;
            railTicks[i].rectTransform.anchoredPosition = new Vector2(x0 + i * 32f, 0f);
            Color c = i < curRoundIdx ? new Color(0.62f, 0.69f, 0.78f, 1f)
                : (i == curRoundIdx ? new Color(0.85f, 0.62f, 0.18f, 1f) : new Color(0.88f, 0.85f, 0.79f, 1f));
            railTicks[i].color = c;
        }
        if (railStartText != null) railStartText.rectTransform.anchoredPosition = new Vector2(x0 - 39f, 0f);
        if (railEndText != null)
        {
            string t = "第" + n + "轮";
            if (railEndText.text != t) railEndText.text = t;
            railEndText.rectTransform.anchoredPosition = new Vector2(x0 + (n - 1) * 32f + 45f, 0f);
        }
        for (int i = 0; i < railMarkers.Count; i++)
            railMarkers[i].color = railMarkerRounds[i] == curRoundIdx ? new Color(0.85f, 0.62f, 0.18f, 1f) : Brown;
    }

    private void RefreshTabs()
    {
        for (int i = 0; i < tabBg.Count; i++)
        {
            bool on = i == curScn;
            tabBg[i].color = on ? DarkPlate : Parchment;
            tabText[i].color = on ? GoldLight : MutedInk;
        }
        if (filmBtnImg != null)
        {
            bool film = !obsMode && !editMode && !packMode && !stageMode && !directorMode;
            filmBtnImg.color = film ? GoldActive : Parchment;
            filmBtnText.color = film ? Color.white : MutedInk;
            obsBtnImg.color = obsMode ? GoldActive : Parchment;
            obsBtnText.color = obsMode ? Color.white : MutedInk;
            editBtnImg.color = editMode ? GoldActive : Parchment;
            editBtnText.color = editMode ? Color.white : MutedInk;
            if (packBtnImg != null)
            {
                packBtnImg.color = packMode ? GoldActive : Parchment;
                packBtnText.color = packMode ? Color.white : MutedInk;
            }
        }
        if (stageBtnImg != null)
        {
            stageBtnImg.color = stageMode ? GoldActive : Parchment;
            stageBtnText.color = stageMode ? Color.white : MutedInk;
        }
        if (directorBtnImg != null)
        {
            directorBtnImg.color = directorMode ? GoldActive : Parchment;
            directorBtnText.color = directorMode ? Color.white : MutedInk;
        }
        if (rerunBtnImg != null)
        {
            bool running = sandboxProc != null;
            rerunBtnImg.color = running ? GoldActive : Parchment;
            rerunBtnText.text = running ? "重跑中" : "重跑";
            rerunBtnText.fontSize = running ? 13 : 16;
            rerunBtnText.color = running ? Color.white : MutedInk;
        }
    }

    private void RefreshHeader()
    {
        RefreshTabs();
        if (log == null || log.meta == null) return;
        var m = log.meta;
        string title = string.IsNullOrEmpty(m.title) ? m.arm : m.title;
        descText.text = string.IsNullOrEmpty(m.desc) ? title : title + " ｜ " + m.desc;
        if (!string.IsNullOrEmpty(m.stats))
            statsText.text = m.stats + (string.IsNullOrEmpty(m.displayNote) ? "" : " ｜ " + m.displayNote);
        else
            statsText.text = "消息 " + m.messageCount + " 条 · 镜头 " + m.shotCount + " 个 · 全程 " + F2(m.total) + " 秒"
                + (m.validated ? " · 已校验" : "");
        bool fromSandbox = curScn >= 0 && curScn < scenarios.Count && scenarios[curScn].fromSandbox;
        string packName = m != null && !string.IsNullOrEmpty(m.packTitle) ? m.packTitle : "";
        string prov = (fromSandbox ? "沙盒派生场景" : "内置场景")
            + (packName.Length > 0 ? " · 剧本「" + packName + "」" : "")
            + " · 随机种子 " + m.seed
            + (string.IsNullOrEmpty(m.textNote) ? "" : " · " + m.textNote)
            + " · " + (m.validated ? "已校验" : "未校验");
        provTextC.text = prov;
        if (editMode) RefreshEditorBadge();
        if (packMode) RefreshPackStatus();
        if (stageMode) RefreshStageBadge();
        if (directorMode) RefreshDirectorBadge();
    }

    private void RefreshFilmChrome(int idx)
    {
        if (idx < 0 || idx >= views.Count) return;
        var s = views[idx].shot;
        int count = log != null && log.meta != null ? (log.meta.shotCount > 0 ? log.meta.shotCount : views.Count) : views.Count;
        string label = string.IsNullOrEmpty(s.rule_title) ? s.rule_note : s.rule_title;
        if (statusBadgeText != null) statusBadgeText.text = "回放 · 第 " + (idx + 1) + "/" + count + " 镜 · 第 " + s.round + " 轮 · " + label;
        RefreshStrip(s.round_index);
        RefreshRail(s.round_index);
    }

    // ---- scenario / mode switching ------------------------------------------------------

    private void SwitchScenario(int idx)
    {
        if (idx < 0 || idx >= scenarios.Count || idx == curScn) return;
        ActivateScenario(idx);
    }

    private void ActivateScenario(int idx)
    {
        if (idx < 0 || idx >= scenarios.Count) return;
        curScn = idx;
        var sc = scenarios[idx];
        log = sc.log;
        eventById = sc.events;
        messageById = sc.messages;
        ApplyMetaLabels(log.meta);
        for (int i = 0; i < 5; i++)
            if (stripLabels[i] != null) stripLabels[i].text = GroupIds[i] + " " + GroupLabels[i];
        total = log.meta != null ? log.meta.total : 0f;
        if (total <= 0f && log.shots != null)
            foreach (var s in log.shots) if (s != null) total = Mathf.Max(total, s.t0 + s.dur);
        elapsed = 0f; filmPaused = false; curShot = -1;
        obsRound = 0; obsPlaying = false; obsPlayTimer = 0f;
        RebuildShots();
        RebuildRailMarkers();
        RebuildRoster();
        if (!rosterIndexById.ContainsKey(obsAgent))
            obsAgent = rosterIndexById.ContainsKey("D-1") ? "D-1" : (rosterCells.Count > 0 ? rosterCells[0].id : "");
        obsDirty = true;
        UpdateModeVisibility();
        if (editMode) LoadEditorForCurrent();
        RefreshHeader();
        if (obsMode) RefreshObserver();
        else if (editMode) RebuildEditor();
        else if (packMode) RefreshPackStatus();
        else if (stageMode) StageOnScenarioActivated();
        else if (directorMode) DirectorOnScenarioActivated();
        else if (views.Count > 0) RefreshFilmChrome(0);
        else if (statusBadgeText != null) statusBadgeText.text = "回放 · 无镜头";
        if (!directorMode) DirectorOnScenarioActivated();
    }

    private int CurrentViewMode()
    {
        return directorMode ? 5 : (stageMode ? 4 : (packMode ? 3 : (editMode ? 2 : (obsMode ? 1 : 0))));
    }

    private void SetMode(int mode)
    {
        bool obs = mode == 1, edit = mode == 2, pack = mode == 3, stage = mode == 4, dir = mode == 5;
        if (obsMode == obs && editMode == edit && packMode == pack && stageMode == stage && directorMode == dir) return;
        if (editMode && editorCfg != null && !string.IsNullOrEmpty(editorSrcId)) editDrafts[editorSrcId] = editorCfg;
        bool wasEdit = editMode;
        bool wasStage = stageMode;
        bool wasDirector = directorMode;
        if (packMode && !pack) CommitFocusedField();
        obsMode = obs;
        editMode = edit;
        packMode = pack;
        stageMode = stage;
        directorMode = dir;
        if (edit && !wasEdit) LoadEditorForCurrent();
        if (!edit && !captureMode && UnityEngine.EventSystems.EventSystem.current != null)
            UnityEngine.EventSystems.EventSystem.current.SetSelectedGameObject(null);
        UpdateModeVisibility();
        RefreshTabs();
        if (obs) { obsDirty = true; obsPlayTimer = 0f; }
        else if (!pack && !stage && !dir) { curShot = -1; }
        if (edit) { RefreshHeader(); RebuildEditor(); }
        if (pack) { RefreshHeader(); OnEnterPackMode(); }
        if (stage) { RefreshHeader(); OnEnterStageMode(); }
        if (dir) { RefreshHeader(); OnEnterDirectorMode(); }
        if (wasStage && !stage) stagePlaying = false;
        if (wasDirector && !dir) drPlaying = false;
    }

    private void UpdateModeVisibility()
    {
        if (obsRoot != null && obsRoot.activeSelf != obsMode) obsRoot.SetActive(obsMode);
        bool filmVisible = !obsMode && !editMode && !packMode && !stageMode && !directorMode;
        if (shotsRootT != null && shotsRootT.gameObject.activeSelf != filmVisible) shotsRootT.gameObject.SetActive(filmVisible);
        if (editRoot != null && editRoot.activeSelf != editMode) editRoot.SetActive(editMode);
        if (packRoot != null && packRoot.activeSelf != packMode) packRoot.SetActive(packMode);
        if (stageRoot != null && stageRoot.activeSelf != stageMode) stageRoot.SetActive(stageMode);
        if (dirRoot != null && dirRoot.activeSelf != directorMode) dirRoot.SetActive(directorMode);
        if (titleText != null)
        {
            string t = directorMode ? "引擎场景 · 导演台"
                : stageMode ? "引擎场景 · 场景台"
                : packMode ? "引擎场景 · 剧本台"
                : editMode ? "引擎场景 · 编辑台"
                : obsMode ? "引擎场景 · 观测台"
                : "引擎场景 · 回放台";
            if (titleText.text != t) titleText.text = t;
        }
    }

    private void JumpShot(int idx)
    {
        if (views.Count == 0) return;
        idx = Mathf.Clamp(idx, 0, views.Count - 1);
        elapsed = views[idx].shot.t0 + Mathf.Min(1.2f, views[idx].shot.dur * 0.5f);
        curShot = -1;
    }

    private void JumpToRoundShot(int roundIdx)
    {
        for (int i = 0; i < views.Count; i++)
            if (views[i].shot.round_index == roundIdx) { JumpShot(i); return; }
    }

    private void SetObsRound(int r)
    {
        int n = RoundsCount();
        if (n <= 0) return;
        r = Mathf.Clamp(r, 0, n - 1);
        if (r == obsRound) return;
        obsRound = r; obsDirty = true; obsPlayTimer = 0f;
    }

    private void SelectAgent(string id)
    {
        if (string.IsNullOrEmpty(id) || id == obsAgent) return;
        obsAgent = id; obsDirty = true;
    }

    private void CycleAgent(int dir)
    {
        int n = rosterCells.Count;
        if (n == 0) return;
        int idx;
        if (!rosterIndexById.TryGetValue(obsAgent, out idx)) idx = 0;
        idx = ((idx + dir) % n + n) % n;
        obsAgent = rosterCells[idx].id;
        obsDirty = true;
    }

    // ---- observer console (built once, refreshed from data) ------------------------------

    private void BuildObserver()
    {
        var go = new GameObject("ObsRoot");
        go.transform.SetParent(canvas.transform, false);
        var rt = go.AddComponent<RectTransform>();
        rt.anchorMin = Vector2.zero; rt.anchorMax = Vector2.one; rt.offsetMin = Vector2.zero; rt.offsetMax = Vector2.zero;
        obsRoot = go;
        BuildRosterPanel();
        BuildDetailPanel();
        BuildActivityPanel();
        go.SetActive(false);
    }

    private void BuildRosterPanel()
    {
        var panel = PanelAtTL(obsRoot.transform, "RosterPanel", Parchment, ObsLeft, ObsTop, ObsLeftW, ObsH);
        var edge = panel.AddComponent<Outline>(); edge.effectColor = Brown; edge.effectDistance = new Vector2(2f, -2f); edge.useGraphicAlpha = true;
        rosterTitle = TextAtTL(panel.transform, "Title", "群体名册", 19, Ink, TextAnchor.MiddleLeft, 14f, 8f, 340f, 26f);
        PanelAtTL(panel.transform, "LegendSwatch", GoldActive, 408f, 17f, 14f, 8f);
        TextAtTL(panel.transform, "LegendText", "本轮发言", 13, MutedInk, TextAnchor.MiddleLeft, 426f, 10f, 110f, 20f);
        var content = new GameObject("Content");
        content.transform.SetParent(panel.transform, false);
        var crt = content.AddComponent<RectTransform>();
        crt.anchorMin = new Vector2(0f, 1f); crt.anchorMax = new Vector2(0f, 1f);
        crt.pivot = new Vector2(0f, 1f);
        crt.anchoredPosition = Vector2.zero;
        crt.sizeDelta = new Vector2(ObsLeftW, ObsH);
        rosterContentT = content.transform;
    }

    private void RebuildRoster()
    {
        rosterCells.Clear();
        rosterIndexById.Clear();
        for (int i = 0; i < 5; i++) rosterGroupMean[i] = null;
        if (rosterContentT == null) return;
        for (int i = rosterContentT.childCount - 1; i >= 0; i--) Destroy(rosterContentT.GetChild(i).gameObject);
        var rounds = Rounds();
        if (rounds == null || rounds.Length == 0 || rounds[0].agents == null) return;
        var agents = new List<DemoAgentState>(rounds[0].agents);
        agents.Sort((a, b) =>
        {
            int ga = Array.IndexOf(GroupIds, a.group_id), gb = Array.IndexOf(GroupIds, b.group_id);
            if (ga != gb) return ga.CompareTo(gb);
            return IdNum(a.id).CompareTo(IdNum(b.id));
        });
        float y = 40f;
        for (int gi = 0; gi < 5; gi++)
        {
            string gid = GroupIds[gi];
            var members = new List<DemoAgentState>();
            foreach (var a in agents) if (a.group_id == gid) members.Add(a);
            if (members.Count == 0) continue;
            PanelAtTL(rosterContentT, "gsw" + gi, GroupColors[gi], 14f, y + 3f, 6f, 18f);
            TextAtTL(rosterContentT, "gname" + gi, gid + " " + GroupLabels[gi], 15, Ink, TextAnchor.MiddleLeft, 26f, y, 250f, 24f);
            rosterGroupMean[gi] = TextAtTL(rosterContentT, "gmean" + gi, "", 14, MutedInk, TextAnchor.MiddleRight, 370f, y + 1f, 166f, 22f);
            y += 26f;
            for (int k = 0; k < members.Count; k++)
            {
                var a = members[k];
                float cx = 12f + (k % 5) * 106f;
                float cy = y + (k / 5) * 39f;
                var cellGo = PanelAtTL(rosterContentT, "cell_" + a.id, CellNormal, cx, cy, 102f, 34f);
                var outline = cellGo.AddComponent<Outline>();
                outline.effectColor = Brown; outline.effectDistance = new Vector2(2f, -2f); outline.useGraphicAlpha = true; outline.enabled = false;
                var stripGo = PanelAtTL(cellGo.transform, "strip", GoldActive, 0f, 0f, 102f, 4f);
                var rc = new RosterCell();
                rc.id = a.id; rc.group = a.group_id;
                rc.rt = (RectTransform)cellGo.transform;
                rc.bg = cellGo.GetComponent<Image>();
                rc.outline = outline;
                rc.strip = stripGo.GetComponent<Image>();
                TextAtTL(cellGo.transform, "id", SeatLabel(a.id), 13, Ink, TextAnchor.MiddleLeft, 5f, 6f, 56f, 18f);
                rc.pct = TextAtTL(cellGo.transform, "pct", "", 13, Ink, TextAnchor.MiddleRight, 42f, 6f, 55f, 18f);
                PanelAtTL(cellGo.transform, "track", TrackGrey, 4f, 27f, 94f, 4f);
                var fillGo = PanelAtTL(cellGo.transform, "fill", GroupColors[gi], 4f, 27f, 0f, 4f);
                rc.fillRt = (RectTransform)fillGo.transform;
                rc.fillImg = fillGo.GetComponent<Image>();
                rosterCells.Add(rc);
                rosterIndexById[a.id] = rosterCells.Count - 1;
            }
            int rows = (members.Count + 4) / 5;
            y += rows * 39f + 6f;
        }
    }

    private void BuildDetailPanel()
    {
        var panel = PanelAtTL(obsRoot.transform, "DetailPanel", Parchment, ObsMid, ObsTop, ObsMidW, ObsH);
        var edge = panel.AddComponent<Outline>(); edge.effectColor = Brown; edge.effectDistance = new Vector2(2f, -2f); edge.useGraphicAlpha = true;

        var band = PanelAtTL(panel.transform, "Band", Color.white, 5f, 5f, 470f, 42f);
        detailBand = band.GetComponent<Image>();
        detailBandText = TextAtTL(band.transform, "BandText", "", 19, Color.white, TextAnchor.MiddleLeft, 14f, 6f, 320f, 30f);
        detailBandText.horizontalOverflow = HorizontalWrapMode.Overflow;
        detailRole = TextAtTL(band.transform, "RoleText", "", 14, new Color(1f, 1f, 1f, 0.92f), TextAnchor.MiddleRight, 236f, 8f, 220f, 26f);

        var frame = PanelAtTL(panel.transform, "Frame", new Color(0.20f, 0.15f, 0.11f, 1f), 16f, 58f, 204f, 150f);
        var fedge = frame.AddComponent<Outline>(); fedge.effectColor = new Color(0.78f, 0.68f, 0.50f, 1f); fedge.effectDistance = new Vector2(3f, -3f); fedge.useGraphicAlpha = true;
        var faceGo = PanelAtTL(frame.transform, "Face", Color.white, 6f, 6f, 192f, 138f);
        detailFace = faceGo.GetComponent<Image>();
        detailFace.preserveAspect = true;

        TextAtTL(panel.transform, "BeliefLabel", "信念 belief", 13, MutedInk, TextAnchor.MiddleLeft, 234f, 56f, 150f, 18f);
        detailBelief = TextAtTL(panel.transform, "BeliefValue", "", 46, Ink, TextAnchor.MiddleLeft, 232f, 70f, 240f, 60f);
        detailOpinion = TextAtTL(panel.transform, "Opinion", "", 18, MutedInk, TextAnchor.MiddleLeft, 234f, 128f, 236f, 26f);
        var chip = PanelAtTL(panel.transform, "BehChip", Color.white, 234f, 160f, 156f, 28f);
        detailBehChip = chip.GetComponent<Image>();
        detailBehText = TextAtTL(chip.transform, "BehText", "", 15, Color.white, TextAnchor.MiddleCenter, 0f, 3f, 156f, 22f);
        detailReachVoice = TextAtTL(panel.transform, "ReachVoice", "", 13, MutedInk, TextAnchor.MiddleLeft, 234f, 194f, 236f, 18f);

        string[] labels = { "信任 trust", "效价 valence", "唤醒 arousal", "不确定 uncertainty", "检索 priming", "记忆 memory" };
        for (int i = 0; i < 6; i++)
        {
            float tx = 16f + (i % 3) * 154f, ty = 226f + (i / 3) * 74f;
            var tile = PanelAtTL(panel.transform, "Tile" + i, TileBg, tx, ty, 146f, 66f);
            TextAtTL(tile.transform, "Label", labels[i], 13, MutedInk, TextAnchor.MiddleLeft, 8f, 5f, 132f, 18f);
            detailTileValue[i] = TextAtTL(tile.transform, "Value", "", 22, Ink, TextAnchor.MiddleLeft, 8f, 22f, 132f, 28f);
            var barBg = PanelAtTL(tile.transform, "BarBg", TrackGrey, 8f, 54f, 130f, 5f);
            var fillGo = PanelAtTL(tile.transform, "Fill", Color.white, 8f, 54f, 0f, 5f);
            detailTileFillRt[i] = (RectTransform)fillGo.transform;
            detailTileFillImg[i] = fillGo.GetComponent<Image>();
            if (i == 5) { barBg.SetActive(false); fillGo.SetActive(false); }
        }

        var spark = PanelAtTL(panel.transform, "Spark", new Color(0.955f, 0.92f, 0.835f, 1f), 16f, 378f, 448f, 150f);
        sparkTitle = TextAtTL(spark.transform, "Title", "", 14, Ink, TextAnchor.MiddleLeft, 10f, 5f, 428f, 20f);
        sparkTitle.horizontalOverflow = HorizontalWrapMode.Overflow;
        PanelAtTL(spark.transform, "Ref06", new Color(0.70f, 0.55f, 0.30f, 0.55f), 8f, 73f, 432f, 1.5f);
        for (int i = 0; i < 30; i++)
        {
            var barGo = PanelAtTL(spark.transform, "Bar" + i, new Color(0.85f, 0.82f, 0.76f, 1f), 8f + i * 14.6f, 130f, 9f, 2f);
            sparkBarRt[i] = (RectTransform)barGo.transform;
            sparkBarImg[i] = barGo.GetComponent<Image>();
        }

        recentTitle = TextAtTL(panel.transform, "RecentTitle", "最近公开发言", 14, Ink, TextAnchor.MiddleLeft, 16f, 536f, 448f, 20f);
        recentTitle.horizontalOverflow = HorizontalWrapMode.Overflow;
        recentText = TextAtTL(panel.transform, "RecentText", "", 15, new Color(0.20f, 0.16f, 0.12f, 1f), TextAnchor.UpperLeft, 16f, 558f, 448f, 162f);
        recentText.verticalOverflow = VerticalWrapMode.Truncate;
        recentText.lineSpacing = 0.95f;

        for (int i = 0; i < 5; i++) faceSprites[i] = CloseupSprite(GroupIds[i]);
    }

    private void BuildActivityPanel()
    {
        var panel = PanelAtTL(obsRoot.transform, "ActivityPanel", new Color(0.965f, 0.925f, 0.84f, 0.97f), ObsRight, ObsTop, ObsRightW, ObsH);
        var edge = panel.AddComponent<Outline>(); edge.effectColor = Brown; edge.effectDistance = new Vector2(2f, -2f); edge.useGraphicAlpha = true;
        actHeader = TextAtTL(panel.transform, "Header", "", 19, Ink, TextAnchor.MiddleLeft, 14f, 8f, 628f, 26f);
        delivHeader = TextAtTL(panel.transform, "DelivHeader", "", 14, GoldInk, TextAnchor.MiddleLeft, 14f, 40f, 628f, 20f);
        delivEmpty = TextAtTL(panel.transform, "DelivEmpty", "", 15, MutedInk, TextAnchor.MiddleLeft, 20f, 70f, 600f, 24f);
        for (int i = 0; i < delivRows.Length; i++)
            delivRows[i] = BuildActRow(panel.transform, "DelivRow" + i, 64f + i * 78f, RowPaper);
        sentHeader = TextAtTL(panel.transform, "SentHeader", "", 14, GoldInk, TextAnchor.MiddleLeft, 14f, 458f, 628f, 20f);
        sentEmpty = TextAtTL(panel.transform, "SentEmpty", "", 15, MutedInk, TextAnchor.MiddleLeft, 20f, 488f, 600f, 24f);
        for (int i = 0; i < sentRows.Length; i++)
            sentRows[i] = BuildActRow(panel.transform, "SentRow" + i, 482f + i * 78f, RowPaperB);
    }

    private ActRow BuildActRow(Transform parent, string name, float y, Color bgCol)
    {
        var rowGo = PanelAtTL(parent, name, bgCol, 12f, y, 632f, 74f);
        var sw = PanelAtTL(rowGo.transform, "Swatch", GroupColors[0], 0f, 0f, 5f, 74f);
        var l1 = TextAtTL(rowGo.transform, "L1", "", 15, Ink, TextAnchor.MiddleLeft, 14f, 5f, 606f, 22f);
        l1.supportRichText = true;
        l1.horizontalOverflow = HorizontalWrapMode.Overflow;
        var l2 = TextAtTL(rowGo.transform, "L2", "", 14, RowInk, TextAnchor.UpperLeft, 14f, 28f, 606f, 40f);
        l2.verticalOverflow = VerticalWrapMode.Truncate;
        l2.lineSpacing = 0.95f;
        var r = new ActRow();
        r.root = rowGo; r.rt = (RectTransform)rowGo.transform;
        r.swatch = sw.GetComponent<Image>(); r.line1 = l1; r.line2 = l2;
        r.agent = "";
        return r;
    }

    private void SetTileBar(int i, float v, Color col)
    {
        float w = 130f * Mathf.Clamp01(v);
        detailTileFillRt[i].sizeDelta = new Vector2(w, 5f);
        detailTileFillRt[i].anchoredPosition = new Vector2(8f, -54f);
        detailTileFillImg[i].color = col;
    }

    private void SetTileSigned(int i, float v)
    {
        float w = 65f * Mathf.Abs(v);
        float x = 8f + (v >= 0f ? 65f : 65f - w);
        detailTileFillRt[i].sizeDelta = new Vector2(w, 5f);
        detailTileFillRt[i].anchoredPosition = new Vector2(x, -54f);
        detailTileFillImg[i].color = v >= 0f ? new Color(0.78f, 0.50f, 0.22f, 1f) : new Color(0.36f, 0.50f, 0.70f, 1f);
    }

    private void RefreshObserver()
    {
        obsDirty = false;
        if (log == null) return;
        var rounds = Rounds();
        if (rounds == null || rounds.Length == 0) return;
        obsRound = Mathf.Clamp(obsRound, 0, rounds.Length - 1);
        DemoRound round = rounds[obsRound];
        if (round == null || round.agents == null || round.agents.Length == 0) return;

        obsAgentMap.Clear();
        foreach (var a in round.agents) if (a != null) obsAgentMap[a.id] = a;
        DemoAgentState st;
        if (string.IsNullOrEmpty(obsAgent) || !obsAgentMap.TryGetValue(obsAgent, out st))
        {
            obsAgent = round.agents[0].id;
            st = round.agents[0];
        }

        spoke.Clear();
        if (log.messages != null)
            foreach (var m in log.messages)
                if (m != null && m.round == round.round && !string.IsNullOrEmpty(m.sender)) spoke.Add(m.sender);

        // roster
        rosterTitle.text = "群体名册 · 第 " + round.round + " 轮 · 点击个体";
        for (int i = 0; i < rosterCells.Count; i++)
        {
            var c = rosterCells[i];
            DemoAgentState a;
            float v = obsAgentMap.TryGetValue(c.id, out a) && a != null ? a.belief : 0f;
            bool sel = c.id == obsAgent;
            c.pct.text = Pct(v);
            c.fillRt.sizeDelta = new Vector2(94f * Mathf.Clamp01(v), 4f);
            c.fillImg.color = GroupColor(c.group);
            c.bg.color = sel ? CellSelected : CellNormal;
            c.outline.enabled = sel;
            bool sp = spoke.Contains(c.id);
            if (c.strip.enabled != sp) c.strip.enabled = sp;
        }
        for (int gi = 0; gi < 5; gi++)
            if (rosterGroupMean[gi] != null) rosterGroupMean[gi].text = "均值 " + Pct(GroupMean(round, GroupIds[gi]));

        // detail
        Color gc = GroupColor(st.group_id);
        detailBand.color = BandTint(gc);
        detailBandText.text = st.group_id + " " + GroupLabel(st.group_id) + " · " + SeatLabel(st.id);
        detailRole.text = RoleLabel(st.role);
        int fi = Array.IndexOf(GroupIds, st.group_id);
        Sprite fs = fi >= 0 ? faceSprites[fi] : null;
        detailFace.sprite = fs;
        detailFace.color = fs != null ? Color.white : new Color(1f, 1f, 1f, 0f);
        detailBelief.text = Pct(st.belief);
        detailOpinion.text = OpinionLine(st.belief);
        detailOpinion.color = st.belief >= 0.6f ? new Color(0.70f, 0.24f, 0.18f, 1f)
            : (st.belief < 0.4f ? new Color(0.20f, 0.42f, 0.68f, 1f) : new Color(0.42f, 0.34f, 0.24f, 1f));
        detailBehChip.color = BehaviorColor(st.behavior);
        detailBehText.text = BehaviorLabel(st.behavior);
        detailReachVoice.text = "触达 " + F2(st.reach) + " · 发声 " + F2(st.voice) + " · " + RoleLabel(st.role);

        detailTileValue[0].text = F2(st.trust);
        detailTileValue[1].text = st.valence.ToString("+0.00;-0.00;0.00", CultureInfo.InvariantCulture);
        detailTileValue[2].text = F2(st.arousal);
        detailTileValue[3].text = F2(st.uncertainty);
        detailTileValue[4].text = F2(st.retrieval);
        detailTileValue[5].text = st.memory + " 条";
        SetTileBar(0, st.trust, gc);
        SetTileSigned(1, Mathf.Clamp(st.valence, -1f, 1f));
        SetTileBar(2, st.arousal, gc);
        SetTileBar(3, st.uncertainty, gc);
        SetTileBar(4, st.retrieval, gc);

        // sparkline
        sparkTitle.text = "信念轨迹 第 1–" + rounds.Length + " 轮 · 当前第 " + round.round + " 轮（红线 0.6）";
        for (int i = 0; i < 30; i++)
        {
            bool on = i < rounds.Length;
            if (sparkBarImg[i].gameObject.activeSelf != on) sparkBarImg[i].gameObject.SetActive(on);
            if (!on) continue;
            var ra = AgentAt(rounds[i], obsAgent);
            float v = ra != null ? Mathf.Clamp01(ra.belief) : 0f;
            float h = Mathf.Max(2f, 98f * v);
            sparkBarRt[i].sizeDelta = new Vector2(9f, h);
            sparkBarRt[i].anchoredPosition = new Vector2(8f + i * 14.6f, h - 132f);
            sparkBarImg[i].color = i == obsRound ? GoldActive
                : (i < obsRound ? new Color(gc.r * 0.80f, gc.g * 0.80f, gc.b * 0.80f, 0.85f) : new Color(0.85f, 0.82f, 0.76f, 1f));
        }

        // recent public speech
        LogMessage last = null;
        if (log.messages != null)
            foreach (var m in log.messages)
            {
                if (m == null || m.sender != obsAgent || m.round > round.round) continue;
                if (m.visibility != "public" && m.visibility != "post" && m.visibility != "media") continue;
                if (last == null || m.round >= last.round) last = m;
            }
        recentTitle.text = last != null ? "最近公开发言 · 第 " + last.round + " 轮 · " + KindLabel(last.kind) : "最近公开发言";
        recentText.text = last != null ? (last.text ?? "") : ("第 " + round.round + " 轮前尚未公开发言");

        RefreshActivity(round);

        if (statusBadgeText != null)
            statusBadgeText.text = "观测 · 第 " + round.round + "/" + rounds.Length + " 轮 · " + AgentName(obsAgent) + (obsPlaying ? " · 自动" : "");
        RefreshStrip(obsRound);
        RefreshRail(obsRound);
    }

    private void RefreshActivity(DemoRound round)
    {
        int r = round.round;
        actHeader.text = "本轮动态 · 第 " + r + " 轮 · " + AgentName(obsAgent) + (obsPlaying ? " · 自动播放中" : "");

        deliv.Clear();
        if (log.events != null)
            foreach (var e in log.events)
                if (e != null && e.round == r && e.recipient == obsAgent) deliv.Add(e);
        deliv.Sort((a, b) => Mathf.Abs(b.belief_after - b.belief_before).CompareTo(Mathf.Abs(a.belief_after - a.belief_before)));
        delivHeader.text = "收到消息 · 本轮 " + deliv.Count + " 条（按信念变化大小取前 " + delivRows.Length + "，点击行选中发送者）";
        int dn = Mathf.Min(deliv.Count, delivRows.Length);
        if (delivEmpty.gameObject.activeSelf != (dn == 0)) delivEmpty.gameObject.SetActive(dn == 0);
        delivEmpty.text = AgentName(obsAgent) + " 本轮没有收到消息";
        for (int i = 0; i < delivRows.Length; i++)
        {
            var row = delivRows[i];
            bool on = i < dn;
            if (row.root.activeSelf != on) row.root.SetActive(on);
            if (!on) { row.agent = ""; continue; }
            var e = deliv[i];
            row.agent = e.sender;
            Color sc = GroupColor(GroupOf(e.sender));
            row.swatch.color = sc;
            LogMessage m;
            messageById.TryGetValue(e.message_id, out m);
            string kind = m != null ? KindLabel(m.kind) : "消息";
            string vis = m != null ? VisibilityLabel(m.visibility) : "";
            string visNote = vis.Length > 0 && vis != "公开" && vis != "私下" ? "（" + vis + "）" : "";
            float d = e.belief_after - e.belief_before;
            row.line1.text = "<color=#" + ColorUtility.ToHtmlStringRGB(BandTint(sc)) + ">" + AgentName(e.sender) + "</color> → " + AgentName(e.recipient)
                + " · " + kind + visNote + " · 信念 " + F3(e.belief_before) + "→" + F3(e.belief_after) + "（" + Signed3(d) + "）";
            row.line2.text = m != null && m.text != null ? m.text : "";
        }

        sent.Clear();
        if (log.messages != null)
            foreach (var m in log.messages)
                if (m != null && m.round == r && m.sender == obsAgent) sent.Add(m);
        sentHeader.text = "发出消息 · " + AgentName(obsAgent) + " · " + sent.Count + " 条";
        int sn = Mathf.Min(sent.Count, sentRows.Length);
        if (sentEmpty.gameObject.activeSelf != (sn == 0)) sentEmpty.gameObject.SetActive(sn == 0);
        sentEmpty.text = AgentName(obsAgent) + " 本轮没有发出消息";
        for (int i = 0; i < sentRows.Length; i++)
        {
            var row = sentRows[i];
            bool on = i < sn;
            if (row.root.activeSelf != on) row.root.SetActive(on);
            if (!on) continue;
            var m = sent[i];
            row.swatch.color = GroupColor(GroupOf(m.sender));
            row.line1.text = KindLabel(m.kind) + " · " + VisibilityLabel(m.visibility) + " · " + ChannelLabel(m.channel)
                + " · " + SdqcLabel(m.sdqc) + " · 送达 " + m.recipients + " 人 · 最大变化 " + Signed3(m.max_delta);
            row.line2.text = m.text ?? "";
        }
    }

    // ---- shots --------------------------------------------------------------------------

    private void RebuildShots()
    {
        if (shotsRootT != null)
            for (int i = shotsRootT.childCount - 1; i >= 0; i--) Destroy(shotsRootT.GetChild(i).gameObject);
        views.Clear();
        curShot = -1;
        if (log == null || log.shots == null) return;
        foreach (var s in log.shots)
        {
            if (s == null) continue;
            var v = new ShotView();
            v.shot = s;
            v.root = new GameObject("Shot_" + s.shot_id);
            v.root.transform.SetParent(shotsRootT, false);
            var rt = v.root.AddComponent<RectTransform>();
            rt.anchorMin = Vector2.zero; rt.anchorMax = Vector2.one; rt.offsetMin = Vector2.zero; rt.offsetMax = Vector2.zero;
            v.group = v.root.AddComponent<CanvasGroup>();
            v.group.alpha = 0f;
            if (s.layout == "headline") BuildHeadlineShot(v);
            else if (s.layout == "summary") BuildSummaryShot(v);
            else BuildSpeechShot(v);
            v.root.SetActive(false);
            views.Add(v);
        }
    }

    private GameObject BuildEvidencePanel(Transform parent, ShotView v, float w, float h, Vector2 home)
    {
        var panel = Panel(parent, "Evidence", new Color(0.98f, 0.94f, 0.85f, 0.97f), home, new Vector2(w, h));
        var edge = panel.AddComponent<Outline>();
        edge.effectColor = Brown;
        edge.effectDistance = new Vector2(3f, -3f);
        edge.useGraphicAlpha = true;
        v.evidenceGroup = panel.AddComponent<CanvasGroup>();
        v.evidenceRt = (RectTransform)panel.transform;
        v.evidenceHome = home;

        string hexGold = ColorUtility.ToHtmlStringRGB(GoldInk);
        float left = -w * 0.5f + 28f;
        float innerW = w - 56f;
        float top = h * 0.5f - 30f;

        LogEvent ev;
        LogMessage msg;
        bool hasEvent = eventById.TryGetValue(v.shot.event_id, out ev);
        bool hasMessage = messageById.TryGetValue(v.shot.message_id, out msg);
        string evLab = "";
        if (!string.IsNullOrEmpty(v.shot.event_id))
            EventLabels.TryGetValue(v.shot.event_id, out evLab);
        if (evLab == null) evLab = "";
        string title = "<color=#" + hexGold + ">依据</color>  "
            + (evLab.Length > 0 ? evLab : (msg != null ? KindLabel(msg.kind) : "当轮互动"))
            + (msg != null && evLab.Length > 0 ? "  ·  " + KindLabel(msg.kind) : "");
        if (msg != null && !string.IsNullOrEmpty(msg.text_source))
            title += "  ·  <color=#" + hexGold + ">台词</color> "
                + (msg.text_source == "llm" ? "模型" : (msg.text_source == "scenario" ? "剧本原文" : "模板"));
        TextNode(panel.transform, "EvTitle", title, 20, Ink, TextAnchor.MiddleLeft,
            new Vector2(0f, 0.5f), new Vector2(left, top), new Vector2(innerW, 28f), false);
        if (hasEvent && hasMessage)
        {
            TextNode(panel.transform, "EvRow", AgentName(ev.sender) + " → " + AgentName(ev.recipient) + "  ·  第 " + ev.round + " 轮"
                + "  ·  送达 " + msg.recipients + " 人  ·  " + KindLabel(msg.kind) + " / " + VisibilityLabel(msg.visibility)
                + " / " + ChannelLabel(msg.channel),
                18, new Color(0.25f, 0.21f, 0.17f, 1f), TextAnchor.MiddleLeft,
                new Vector2(0f, 0.5f), new Vector2(left, top - 42f), new Vector2(innerW, 26f), false);
            float delta = ev.belief_after - ev.belief_before;
            TextNode(panel.transform, "EvNumbers", "信念 " + F3(ev.belief_before) + " → " + F3(ev.belief_after)
                + "（" + Signed3(delta) + "）  ·  信任 " + F2(ev.trust) + "  ·  置信 " + F3(ev.confidence),
                20, Ink, TextAnchor.MiddleLeft,
                new Vector2(0f, 0.5f), new Vector2(left, top - 84f), new Vector2(innerW, 28f), false);
        }
        string rulePlain = v.shot.rule_title + " — " + v.shot.rule_note;
        TextNode(panel.transform, "EvRule", "<color=#" + hexGold + ">选镜</color>  " + v.shot.rule_title
            + " — " + v.shot.rule_note, 17, new Color(0.25f, 0.21f, 0.17f, 1f), TextAnchor.UpperLeft,
            new Vector2(0f, 1f), new Vector2(left, top - 108f), new Vector2(innerW, 48f), false);
        float attY = top - 108f - (LineCount(rulePlain, 17f, innerW) - 1) * 23f - 46f;
        string hexAtt = ColorUtility.ToHtmlStringRGB(AttitudeFill(v.shot.attitude));
        TextNode(panel.transform, "EvAttitude", "<color=#" + hexGold + ">态度</color>  <color=#" + hexAtt + ">" + v.shot.attitude
            + "</color> — " + v.shot.attitude_rule, 17, new Color(0.25f, 0.21f, 0.17f, 1f), TextAnchor.MiddleLeft,
            new Vector2(0f, 0.5f), new Vector2(left, attY), new Vector2(innerW, 26f), false);
        return panel;
    }

    private SpeechBubble MakeSpeech(Transform parent, string tag, string name, string role, string attitude, string body, float width, int fontSize, Vector2 home)
    {
        var b = new SpeechBubble();
        float colX = -width * 0.5f + 30f;
        float colW = width - 30f - 24f;
        float lineH = Mathf.Ceil(fontSize * 1.24f);
        int lines = LineCount(body, fontSize, colW);
        float h = 12f + 32f + 4f + lines * lineH + 14f;
        h = Mathf.Max(h, 122f);
        b.width = width; b.height = h; b.body = body; b.home = home;
        b.root = new GameObject("Speech");
        b.root.transform.SetParent(parent, false);
        b.rt = b.root.AddComponent<RectTransform>();
        b.rt.anchorMin = b.rt.anchorMax = new Vector2(0.5f, 0.5f);
        b.rt.pivot = new Vector2(0.5f, 0.5f);
        b.rt.sizeDelta = new Vector2(width, h);
        b.rt.anchoredPosition = home;

        ImageNode(b.root.transform, "Shadow", white, new Color(0f, 0f, 0f, 0.20f), new Vector2(0.5f, 0.5f), new Vector2(5f, -5f), new Vector2(width, h));
        var bg = Panel(b.root.transform, "Paper", BubbleCream, Vector2.zero, new Vector2(width, h));
        var edge = bg.AddComponent<Outline>();
        edge.effectColor = Brown;
        edge.effectDistance = new Vector2(3f, -3f);
        edge.useGraphicAlpha = true;

        Color fill = AttitudeFill(attitude);
        float headerY = h * 0.5f - 26f;
        float cursor = colX;
        var tagChip = Panel(b.root.transform, "ChannelTag", new Color(0.32f, 0.24f, 0.17f, 1f), new Vector2(cursor + 23f, headerY), new Vector2(46f, 24f));
        TextNode(tagChip.transform, "ChannelTagText", tag, 15, new Color(1f, 0.94f, 0.80f, 1f), TextAnchor.MiddleCenter,
            new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(46f, 22f), false);
        cursor += 46f + 8f;
        float nameW = TextWidth(name, 26f);
        TextNode(b.root.transform, "Name", name, 26, BubbleInk, TextAnchor.MiddleLeft,
            new Vector2(0f, 0.5f), new Vector2(cursor, headerY), new Vector2(Mathf.Max(150f, nameW + 14f), 34f), false);
        float roleW = TextWidth(role, 16f);
        TextNode(b.root.transform, "Role", role, 16, RoleInk, TextAnchor.MiddleLeft,
            new Vector2(0f, 0.5f), new Vector2(cursor + nameW + 6f, headerY - 1f), new Vector2(140f, 26f), false);
        float tagW = TextWidth(attitude, 18f) + 18f;
        var tag2 = Panel(b.root.transform, "AttitudeTag", fill, new Vector2(cursor + nameW + 6f + roleW + 8f + tagW * 0.5f, headerY), new Vector2(tagW, 26f));
        TextNode(tag2.transform, "AttitudeText", attitude, 18, Color.white, TextAnchor.MiddleCenter,
            new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(tagW, 24f), false);

        b.bodyText = TextNode(b.root.transform, "Body", "", fontSize, BubbleInk, TextAnchor.UpperLeft,
            new Vector2(0f, 1f), new Vector2(colX, h * 0.5f - 46f), new Vector2(colW, lines * lineH + 8f), false);
        b.bodyText.supportRichText = true;
        b.bodyText.lineSpacing = 0.92f;

        // Attitude accent bar on the left edge + stepped pixel tail pointing at the speaker card.
        Box(b.root.transform, new Vector2(-width * 0.5f + 11f, 0f), new Vector2(6f, h - 18f), fill);
        int[] steps = { 18, 13, 8 };
        float along = -18f;
        for (int i = 0; i < 3; i++)
        {
            float d = 6f + i * 10f;
            Vector2 p = new Vector2(-(width * 0.5f + d), along);
            Box(b.root.transform, p, Vector2.one * (steps[i] + 6f), Brown);
            Box(b.root.transform, p, Vector2.one * steps[i], BubbleCream);
        }
        return b;
    }

    private void BuildSpeechShot(ShotView v)
    {
        var s = v.shot;
        LogMessage msg = null;
        messageById.TryGetValue(s.message_id, out msg);
        DemoRound round = ScenarioRound(s.round_index);

        // --- speaker card (left) ---
        var card = Panel(v.root.transform, "SpeakerCard", Parchment, SpeechCardHome, new Vector2(440f, 540f));
        var edge = card.AddComponent<Outline>();
        edge.effectColor = Brown;
        edge.effectDistance = new Vector2(4f, -4f);
        edge.useGraphicAlpha = true;
        v.cardRt = (RectTransform)card.transform;
        v.cardGroup = card.AddComponent<CanvasGroup>();
        Color gc = GroupColor(s.speaker_group);
        string dispName = AgentName(s.speaker);
        string dispRole = RoleUnlessInName(dispName, s.role_label);
        var band = Panel(card.transform, "Band", BandTint(gc), new Vector2(0f, 238f), new Vector2(424f, 46f));
        TextNode(band.transform, "BandText", s.speaker_group + " " + GroupLabel(s.speaker_group) + " · " + dispName,
            22, Color.white, TextAnchor.MiddleCenter, new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(410f, 34f), false);
        var frame = Panel(card.transform, "PortraitFrame", new Color(0.20f, 0.15f, 0.11f, 1f), new Vector2(0f, 88f), new Vector2(330f, 236f));
        var fedge = frame.AddComponent<Outline>();
        fedge.effectColor = new Color(0.78f, 0.68f, 0.50f, 1f);
        fedge.effectDistance = new Vector2(3f, -3f);
        fedge.useGraphicAlpha = true;
        var face = ImageNode(frame.transform, "Face", CloseupSprite(s.speaker_group), Color.white, new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(306f, 212f));
        face.preserveAspect = true;
        TextNode(card.transform, "SpeakerName", dispName, 30, Ink, TextAnchor.MiddleCenter,
            new Vector2(0.5f, 0.5f), new Vector2(0f, -68f), new Vector2(400f, 40f), false);
        TextNode(card.transform, "SpeakerRole", dispRole, 19, new Color(0.35f, 0.28f, 0.20f, 1f), TextAnchor.MiddleCenter,
            new Vector2(0.5f, 0.5f), new Vector2(0f, -106f), new Vector2(400f, 28f), false);
        var attChip = Panel(card.transform, "AttChip", AttitudeFill(s.attitude), new Vector2(0f, -148f), new Vector2(76f, 30f));
        var attEdge = attChip.AddComponent<Outline>();
        attEdge.effectColor = new Color(0.20f, 0.14f, 0.09f, 0.55f);
        attEdge.effectDistance = new Vector2(1.5f, -1.5f);
        attEdge.useGraphicAlpha = true;
        TextNode(attChip.transform, "AttText", s.attitude, 19, Color.white, TextAnchor.MiddleCenter,
            new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(74f, 26f), false);
        DemoAgentState st = AgentAt(round, s.speaker);
        string stateLine = st != null
            ? "信念 " + F2(st.belief) + " · 信任 " + F2(st.trust) + " · 唤醒 " + F2(st.arousal) + " · 不确定 " + F2(st.uncertainty)
            : "媒体出口账号 · 没有个人状态";
        TextNode(card.transform, "StateLine", stateLine, 15, new Color(0.35f, 0.31f, 0.27f, 1f), TextAnchor.MiddleCenter,
            new Vector2(0.5f, 0.5f), new Vector2(0f, -196f), new Vector2(416f, 24f), false);

        // --- speech bubble (right, top) ---
        string body = msg != null ? msg.text : "";
        int fontSize = 36;
        float headerW = 30f + 46f + 8f + TextWidth(dispName, 26f) + 6f + TextWidth(dispRole, 16f) + 8f + TextWidth(s.attitude, 18f) + 18f + 24f;
        float bodyW = TextWidth(body, fontSize) + 30f + 24f + 14f;
        float width = Mathf.Clamp(Mathf.Max(480f, Mathf.Max(headerW + 16f, bodyW)), 480f, 830f);
        if (body.Length > 21)
        {
            // Up to 24 full-width chars per line; pick a capacity whose wrapped tail is not a 1–2 char orphan (e.g. "。").
            int cap = 0;
            if (body.Length <= 24) cap = body.Length;
            else
            {
                for (int c = 22; c <= 24 && cap == 0; c++)
                    if (body.Length % c == 0 || body.Length % c >= 3) cap = c;
                if (cap == 0) cap = 21;
            }
            width = Mathf.Clamp(Mathf.Max(480f, Mathf.Max(headerW + 16f, cap * fontSize + 30f + 24f + 10f)), 480f, 932f);
        }
        v.bubble = MakeSpeech(v.root.transform, s.channel_tag, dispName, dispRole, s.attitude, body, width, fontSize, SpeechBubbleHome);
        v.bubble.root.SetActive(false);

        // --- evidence panel (right, bottom) ---
        BuildEvidencePanel(v.root.transform, v, SpeechEvidenceW, EvidenceH, SpeechEvidenceHome);
    }

    private void BuildHeadlineShot(ShotView v)
    {
        var s = v.shot;
        LogMessage msg = null;
        messageById.TryGetValue(s.message_id, out msg);
        Color gc = GroupColor(s.speaker_group);

        var card = Panel(v.root.transform, "HeadlineCard", Parchment, new Vector2(0f, 95f), new Vector2(1120f, 330f));
        var edge = card.AddComponent<Outline>();
        edge.effectColor = Brown;
        edge.effectDistance = new Vector2(4f, -4f);
        edge.useGraphicAlpha = true;
        v.cardRt = (RectTransform)card.transform;
        v.cardGroup = card.AddComponent<CanvasGroup>();
        var band = Panel(card.transform, "Band", BandTint(gc), new Vector2(0f, 136f), new Vector2(1108f, 52f));
        TextNode(band.transform, "BandText", "媒体报道 · " + AgentName(s.speaker) + " · " + s.role_label, 24, Color.white, TextAnchor.MiddleCenter,
            new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(1080f, 36f), false);
        string text = msg != null ? msg.text : "";
        var head = TextNode(card.transform, "Headline", text, 40, BubbleInk, TextAnchor.MiddleCenter,
            new Vector2(0.5f, 0.5f), new Vector2(0f, 38f), new Vector2(1040f, 100f), false);
        head.horizontalOverflow = HorizontalWrapMode.Wrap;
        string sub = "第 " + s.round + " 轮 · 送达 " + (msg != null ? msg.recipients.ToString() : "—") + " 人";
        if (msg != null)
            sub += " · 最大变化 " + Signed3(msg.max_delta) + " → " + AgentName(msg.top_recipient)
                + "（" + F2(msg.top_belief_before) + " → " + F2(msg.top_belief_after) + "）";
        TextNode(card.transform, "SubRow", sub, 20, new Color(0.35f, 0.28f, 0.20f, 1f), TextAnchor.MiddleCenter,
            new Vector2(0.5f, 0.5f), new Vector2(0f, -46f), new Vector2(1040f, 30f), false);
        var attChip = Panel(card.transform, "AttChip", AttitudeFill(s.attitude), new Vector2(0f, -104f), new Vector2(136f, 32f));
        var attEdge = attChip.AddComponent<Outline>();
        attEdge.effectColor = new Color(0.20f, 0.14f, 0.09f, 0.55f);
        attEdge.effectDistance = new Vector2(1.5f, -1.5f);
        attEdge.useGraphicAlpha = true;
        TextNode(attChip.transform, "AttText", "态度 · " + s.attitude, 19, Color.white, TextAnchor.MiddleCenter,
            new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(132f, 28f), false);

        BuildEvidencePanel(v.root.transform, v, HeadlineEvidenceW, EvidenceH, HeadlineEvidenceHome);
    }

    private void BuildSummaryShot(ShotView v)
    {
        var s = v.shot;
        DemoRound round = ScenarioRound(s.round_index);
        string armName = log != null && log.meta != null && !string.IsNullOrEmpty(log.meta.shortName) ? log.meta.shortName : "示例";
        int seed = log != null && log.meta != null ? log.meta.seed : 0;

        var card = Panel(v.root.transform, "SummaryCard", Parchment, new Vector2(0f, 85f), new Vector2(1180f, 480f));
        var edge = card.AddComponent<Outline>();
        edge.effectColor = Brown;
        edge.effectDistance = new Vector2(4f, -4f);
        edge.useGraphicAlpha = true;
        v.cardRt = (RectTransform)card.transform;
        v.cardGroup = card.AddComponent<CanvasGroup>();
        var band = Panel(card.transform, "Band", new Color(0.15f, 0.41f, 0.68f, 1f), new Vector2(0f, 204f), new Vector2(1168f, 54f));
        TextNode(band.transform, "BandText", "第 " + s.round + " 轮 · " + armName + " 终局 · 随机种子 " + seed, 25, Color.white, TextAnchor.MiddleCenter,
            new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(1140f, 38f), false);

        float[] rowY = { 128f, 66f, 4f, -58f, -120f };
        string hexGold = ColorUtility.ToHtmlStringRGB(GoldInk);
        for (int i = 0; i < 5; i++)
        {
            float mean = GroupMean(round, GroupIds[i]);
            float y = rowY[i];
            TextNode(card.transform, "Label" + i, GroupIds[i] + " " + GroupLabels[i], 23, Ink, TextAnchor.MiddleLeft,
                new Vector2(0f, 0.5f), new Vector2(-560f, y), new Vector2(150f, 32f), false);
            Panel(card.transform, "Track" + i, new Color(0.84f, 0.85f, 0.86f, 1f), new Vector2(-200f, y - 1f), new Vector2(380f, 14f));
            Color fillCol = mean >= 0.6f ? new Color(0.92f, 0.40f, 0.34f, 1f)
                : (mean < 0.4f ? new Color(0.32f, 0.60f, 0.92f, 1f) : new Color(0.72f, 0.74f, 0.76f, 1f));
            var fill = ImageNode(card.transform, "Fill" + i, white, fillCol, new Vector2(0.5f, 0.5f), new Vector2(-390f, y - 1f), new Vector2(0f, 14f));
            v.barFills.Add(fill);
            v.barMeans.Add(mean);
            TextNode(card.transform, "Value" + i, mean.ToString("0.00", CultureInfo.InvariantCulture), 24, Ink, TextAnchor.MiddleRight,
                new Vector2(1f, 0.5f), new Vector2(80f, y), new Vector2(90f, 32f), false);
            TextNode(card.transform, "Pct" + i, Mathf.RoundToInt(mean * 100f) + "%", 22, Ink, TextAnchor.MiddleLeft,
                new Vector2(0f, 0.5f), new Vector2(100f, y), new Vector2(80f, 30f), false);
            TextNode(card.transform, "Opinion" + i, OpinionLine(mean), 20, MutedInk, TextAnchor.MiddleLeft,
                new Vector2(0f, 0.5f), new Vector2(190f, y), new Vector2(260f, 30f), false);
        }
        Box(card.transform, new Vector2(0f, -156f), new Vector2(1120f, 2f), new Color(0.86f, 0.80f, 0.68f, 1f));
        float overall = OverallMean(round);
        int t50 = -1;
        if (log != null && log.meta != null) t50 = log.meta.t50;
        if (t50 == 0 && armTreatment != null) t50 = Mathf.RoundToInt(armTreatment.t50);
        string overallLine = "全体信念均值 " + F2(overall) + " · 跨过 0.6 门槛："
            + (t50 > 0 ? "第 " + t50 + " 轮" : "未跨过") + " · " + OpinionLine(overall);
        TextNode(card.transform, "Overall", overallLine, 25, Ink, TextAnchor.MiddleCenter,
            new Vector2(0.5f, 0.5f), new Vector2(0f, -186f), new Vector2(1100f, 34f), false);
        string logLine = "模拟规模  " + log.meta.eventCount + " 条事件 · " + log.meta.messageCount + " 条消息 · "
            + log.meta.expressionCount + " 条表达 · " + log.meta.rounds + " 轮 · " + log.meta.agents + " 人";
        TextNode(card.transform, "LogScale", logLine, 18, new Color(0.35f, 0.28f, 0.20f, 1f), TextAnchor.MiddleCenter,
            new Vector2(0.5f, 0.5f), new Vector2(0f, -222f), new Vector2(1100f, 28f), false);

        var foot = TextNode(v.root.transform, "SummaryFoot",
            "口径：群体均值取示例运行第 " + s.round + " 轮（随机种子 " + seed + "）；规模为整场模拟的统计",
            17, MutedInk, TextAnchor.MiddleCenter, new Vector2(0.5f, 0.5f), new Vector2(0f, -205f), new Vector2(1200f, 26f), false);
        v.footnoteGroup = foot.gameObject.AddComponent<CanvasGroup>();
    }

    // ---- per-frame driving --------------------------------------------------------------

    private void DriveSpeech(ShotView v, int idx, float lt)
    {
        float enter = EaseOut(Mathf.Clamp01(lt / 0.35f));
        v.cardRt.anchoredPosition = new Vector2(SpeechCardHome.x - 300f * (1f - enter), SpeechCardHome.y);
        v.cardGroup.alpha = Mathf.Clamp01(lt / 0.22f);

        bool bubbleOn = lt >= 0.15f;
        if (v.bubble.root.activeSelf != bubbleOn) v.bubble.root.SetActive(bubbleOn);
        if (bubbleOn)
        {
            float bt = lt - 0.15f;
            float pop = PopScale(bt);
            v.bubble.rt.localScale = new Vector3(pop, pop, 1f);
            v.bubble.rt.anchoredPosition = v.bubble.home + new Vector2(0f, Mathf.Sin(Now * 2.4f + idx * 1.3f) * 2f);
            float tl = lt - 0.35f;
            int vis = Mathf.FloorToInt(tl / 0.035f);
            int len = v.bubble.body.Length;
            v.bubble.bodyText.text = vis <= 0 ? "" : (vis >= len ? v.bubble.body : v.bubble.body.Substring(0, vis));
        }

        float ea = EaseOut(Mathf.Clamp01((lt - 0.55f) / 0.40f));
        v.evidenceGroup.alpha = ea;
        v.evidenceRt.anchoredPosition = new Vector2(v.evidenceHome.x, v.evidenceHome.y - 18f * (1f - ea));
    }

    private void DriveHeadline(ShotView v, float lt)
    {
        float p = EaseOutBack(Mathf.Clamp01((lt - 0.08f) / 0.34f));
        float sc = Mathf.LerpUnclamped(0.92f, 1f, p);
        v.cardRt.localScale = new Vector3(sc, sc, 1f);
        v.cardGroup.alpha = Mathf.Clamp01(lt / 0.20f);
        float ea = EaseOut(Mathf.Clamp01((lt - 0.50f) / 0.40f));
        v.evidenceGroup.alpha = ea;
        v.evidenceRt.anchoredPosition = new Vector2(v.evidenceHome.x, v.evidenceHome.y - 18f * (1f - ea));
    }

    private void DriveSummary(ShotView v, float lt)
    {
        float p = EaseOutBack(Mathf.Clamp01((lt - 0.08f) / 0.34f));
        float sc = Mathf.LerpUnclamped(0.94f, 1f, p);
        v.cardRt.localScale = new Vector3(sc, sc, 1f);
        v.cardGroup.alpha = Mathf.Clamp01(lt / 0.24f);
        for (int i = 0; i < v.barFills.Count; i++)
        {
            float gp = EaseOut(Mathf.Clamp01((lt - 0.60f - i * 0.14f) / 0.55f));
            float w = 380f * Mathf.Clamp01(v.barMeans[i]) * gp;
            var rt = v.barFills[i].rectTransform;
            rt.sizeDelta = new Vector2(w, 14f);
            rt.anchoredPosition = new Vector2(-390f + w * 0.5f, rt.anchoredPosition.y);
        }
        if (v.footnoteGroup != null) v.footnoteGroup.alpha = Mathf.Clamp01((lt - 0.9f) / 0.4f);
    }

    // ---- sandbox runner (step 2): background re-run via scripts/sandbox_runner.py ----------

    // The player spawns python on the scenario's own source file (meta.config) with seed + 1 and
    // watches runs/sandbox/jobs/player_job.json (--progress-file). A finished run lands in
    // runs/sandbox/scenario_<id>.json and is picked up as a new tab without restarting.
    private void TryStartSandboxRerun()
    {
        if (sandboxProc != null)
        {
            ShowSandboxBanner(0, "沙盒运行中：" + sandboxJobLabel + " · 请等当前任务结束", 3f);
            return;
        }
        if (string.IsNullOrEmpty(sandboxRepo))
        {
            ShowSandboxBanner(2, "未找到模拟引擎目录——重跑需从完整仓库的播放器运行", 12f);
            return;
        }
        if (curScn < 0 || curScn >= scenarios.Count) return;
        var sc = scenarios[curScn];
        if (string.IsNullOrEmpty(sc.sourceRel) || !File.Exists(Path.Combine(sandboxRepo, sc.sourceRel)))
        {
            ShowSandboxBanner(2, "当前场景没有可用于重跑的来源文件", 12f);
            return;
        }
        StartSandboxJob(sc, "");
    }

    private void StartSandboxJob(Scenario sc, string extraSet)
    {
        if (sandboxProc != null) return;
        var m = sc.log.meta;
        int nextSeed = m.seed + 1;
        string label = (string.IsNullOrEmpty(m.shortName) ? m.scenarioId : m.shortName) + " → 随机种子 " + nextSeed;
        string extra = "--set seed=" + nextSeed + (string.IsNullOrEmpty(extraSet) ? "" : " --set " + extraSet);
        StartSandboxProcess(label, sc.sourceRel, extra, false);
    }

    private void StartSandboxProcess(string label, string configRel, string extraArgs, bool editorRun)
    {
        StartSandboxProcessCore(label, "--config " + configRel + (string.IsNullOrEmpty(extraArgs) ? "" : " " + extraArgs), editorRun);
    }

    private void StartSandboxProcessCore(string label, string coreArgs, bool editorRun)
    {
        if (sandboxProc != null) return;
        string jobsDir = Path.Combine(sandboxRepo, "runs", "sandbox", "jobs");
        try { Directory.CreateDirectory(jobsDir); }
        catch (Exception exc) { ShowSandboxBanner(2, "无法创建沙盒工作目录：" + exc.Message, 12f); return; }
        sandboxProgressPath = Path.Combine(jobsDir, "player_job.json");
        try { if (File.Exists(sandboxProgressPath)) File.Delete(sandboxProgressPath); }
        catch (Exception) { }
        string py = Environment.GetEnvironmentVariable("COGMEM_PYTHON");
        if (string.IsNullOrEmpty(py)) py = "python";
        string arguments = "-u scripts/sandbox_runner.py " + coreArgs
            + " --progress-file runs/sandbox/jobs/player_job.json";
        var psi = new System.Diagnostics.ProcessStartInfo();
        psi.FileName = py;
        psi.Arguments = arguments;
        psi.WorkingDirectory = sandboxRepo;
        psi.UseShellExecute = false;
        psi.CreateNoWindow = true;
        psi.RedirectStandardOutput = true;
        psi.RedirectStandardError = true;
        psi.EnvironmentVariables["PYTHONPATH"] = Path.Combine(sandboxRepo, "src");
        psi.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
        psi.EnvironmentVariables["PYTHONUTF8"] = "1";
        lock (sandboxLogLock) sandboxLog.Length = 0;
        var proc = new System.Diagnostics.Process();
        proc.StartInfo = psi;
        proc.OutputDataReceived += (s, e) => AppendSandboxLog(e.Data);
        proc.ErrorDataReceived += (s, e) => AppendSandboxLog(e.Data);
        try { proc.Start(); }
        catch (Exception exc)
        {
            try { proc.Dispose(); } catch (Exception) { }
            sandboxState = "error";
            sandboxFromEditor = false;
            ShowSandboxBanner(2, "无法启动 python（" + exc.Message + "）——请确认 PATH 中有 python 或设置 COGMEM_PYTHON", 14f);
            if (editMode) SyncEditorValues();
            return;
        }
        proc.BeginOutputReadLine();
        proc.BeginErrorReadLine();
        sandboxProc = proc;
        sandboxProgress = null;
        sandboxJobLabel = label;
        sandboxState = "run";
        sandboxFromEditor = editorRun;
        sandboxNextPoll = 0f;
        ShowSandboxBanner(0, "沙盒重跑中：" + label + " · 启动引擎…", 0f);
        RefreshTabs();
        if (editMode) SyncEditorValues();
    }

    private void AppendSandboxLog(string line)
    {
        if (line == null) return;
        lock (sandboxLogLock)
        {
            sandboxLog.AppendLine(line);
            if (sandboxLog.Length > 20000) sandboxLog.Remove(0, sandboxLog.Length - 16000);
        }
    }

    private SandboxProgress ReadSandboxProgress()
    {
        if (string.IsNullOrEmpty(sandboxProgressPath) || !File.Exists(sandboxProgressPath)) return null;
        try
        {
            // share delete so the runner's os.replace(tmp, path) on Windows never hits a lock
            string json;
            using (var fs = new FileStream(sandboxProgressPath, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
            using (var sr = new StreamReader(fs, Encoding.UTF8))
                json = sr.ReadToEnd();
            if (string.IsNullOrEmpty(json)) return null;
            return JsonUtility.FromJson<SandboxProgress>(json);
        }
        catch (Exception) { return null; }
    }

    private void PollSandbox(bool force = false)
    {
        if (sandboxProc == null) return;
        float now = Time.realtimeSinceStartup;
        if (!force && now < sandboxNextPoll) return;
        sandboxNextPoll = now + 0.25f;
        var p = ReadSandboxProgress();
        if (p != null) sandboxProgress = p;
        bool exited;
        try { exited = sandboxProc.HasExited; }
        catch (Exception) { exited = true; }
        if (!exited)
        {
            if (p != null && p.stage == "run")
                ShowSandboxBanner(0, "沙盒重跑中：" + sandboxJobLabel + " · 第 " + p.round + "/" + p.rounds + " 轮 · "
                    + p.elapsed.ToString("0", CultureInfo.InvariantCulture) + " 秒（约 3 分钟，可先看其他页签）", 0f);
            return;
        }
        int code = -1;
        try { code = sandboxProc.ExitCode; } catch (Exception) { }
        try { sandboxProc.WaitForExit(); } catch (Exception) { }
        try { sandboxProc.Dispose(); } catch (Exception) { }
        sandboxProc = null;
        p = ReadSandboxProgress() ?? p;
        sandboxProgress = p;
        if (p != null && p.stage == "error") { FinishSandboxError(p.error); return; }
        if (code == 0 && p != null && p.stage == "done") { FinishSandboxSuccess(p); return; }
        string tail = SandboxLogTail();
        FinishSandboxError(string.IsNullOrEmpty(tail) ? "退出码 " + code : tail);
    }

    private string SandboxLogTail()
    {
        lock (sandboxLogLock)
        {
            string s = sandboxLog.ToString().TrimEnd();
            if (s.Length == 0) return "";
            int nl = s.LastIndexOf('\n');
            return (nl >= 0 ? s.Substring(nl + 1) : s).Trim();
        }
    }

    // F2: re-read runs/sandbox/scenario_*.json from disk and refresh the tabs in place. Used after
    // an external rewrite of a sandbox scenario (e.g. scripts/realize_scenario_voice.py applied
    // LLM voice lines); the editor draft of the current scenario survives.
    private void ReloadSandboxFromDisk()
    {
        if (sandboxProc != null)
        {
            ShowSandboxBanner(0, "沙盒运行中：" + sandboxJobLabel + " · 等任务结束后再按 F2 刷新页签", 3f);
            return;
        }
        if (string.IsNullOrEmpty(sandboxRepo))
        {
            ShowSandboxBanner(2, "未找到模拟引擎目录——无法读取沙盒派生的场景", 8f);
            return;
        }
        string prevId = LogScenarioId();
        int prevIdx = curScn;
        LoadSandboxScenarios();
        CombineScenarios();
        BuildTabs();
        int idx = ScenarioIndexById(prevId);
        if (idx < 0) idx = Mathf.Clamp(prevIdx, 0, Mathf.Max(0, scenarios.Count - 1));
        if (scenarios.Count > 0) ActivateScenario(idx);
        RefreshTabs();
        string msg = "已刷新沙盒页签 · " + sandboxScenarios.Count + " 个 · 当前「"
            + (log != null && log.meta != null && !string.IsNullOrEmpty(log.meta.shortName) ? log.meta.shortName : "-") + "」";
        if (log != null && log.meta != null && !string.IsNullOrEmpty(log.meta.textNote))
            msg += " · " + log.meta.textNote;
        ShowSandboxBanner(1, msg, 6f);
    }

    private void FinishSandboxSuccess(SandboxProgress p)
    {
        string sid = p != null ? p.scenarioId : "";
        bool fromEditor = sandboxFromEditor;
        sandboxFromEditor = false;
        string prevId = LogScenarioId();
        LoadSandboxScenarios();
        CombineScenarios();
        BuildTabs();
        string t50 = p != null && p.t50 > 0 ? "第 " + p.t50.ToString(CultureInfo.InvariantCulture) + " 轮跨线" : "未跨线";
        string finalText = p != null ? F3(p.final) : "?";
        sandboxState = "done";
        if (fromEditor)
        {
            lastEditorResultId = sid;
            cmpBId = sid;
            if (editMode)
            {
                int keep = ScenarioIndexById(prevId);
                if (keep >= 0) curScn = keep;
                RefreshTabs();
                RefreshHeader();
                RebuildEditor();
                ShowSandboxBanner(1, "沙盒完成 · 终局 " + finalText + " · " + t50 + " → 对比 B 已更新", 9f);
            }
            else
            {
                int idx = ScenarioIndexById(sid);
                if (idx < 0) idx = ScenarioIndexById(prevId);
                if (idx >= 0) ActivateScenario(idx);
                ShowSandboxBanner(1, "沙盒完成 · 终局 " + finalText + " · " + t50 + " → 已切到新页签", 9f);
                RefreshTabs();
            }
            return;
        }
        int idx2 = ScenarioIndexById(sid);
        if (idx2 < 0) idx2 = ScenarioIndexById(prevId);
        if (idx2 >= 0) ActivateScenario(idx2);
        ShowSandboxBanner(1, "沙盒完成 · 终局 " + finalText + " · " + t50 + (packMode ? " → 已入页签（点「回放」或「观测」查看）" : " → 已切到新页签"), 9f);
        RefreshTabs();
        if (editMode) RebuildEditor();
    }

    private void FinishSandboxError(string msg)
    {
        if (string.IsNullOrEmpty(msg)) msg = "未知错误";
        if (msg.Length > 220) msg = msg.Substring(0, 220) + "…";
        sandboxState = "error";
        sandboxFromEditor = false;
        ShowSandboxBanner(2, "沙盒失败：" + sandboxJobLabel + " · " + msg, 16f);
        RefreshTabs();
        if (editMode) SyncEditorValues();
    }

    private void ShowSandboxBanner(int kind, string msg, float hideAfter)
    {
        if (sandboxBanner == null) return;
        sandboxBannerImg.color = kind == 2 ? new Color(0.42f, 0.13f, 0.10f, 0.94f)
            : (kind == 1 ? new Color(0.16f, 0.30f, 0.16f, 0.92f) : DarkPlate);
        sandboxBannerText.color = kind == 2 ? new Color(1f, 0.90f, 0.82f, 1f) : GoldLight;
        sandboxBannerText.text = msg;
        if (!sandboxBanner.activeSelf) sandboxBanner.SetActive(true);
        sandboxHideAt = hideAfter > 0f ? Time.realtimeSinceStartup + hideAfter : -1f;
    }

    private void UpdateSandboxBanner()
    {
        if (sandboxBanner == null || !sandboxBanner.activeSelf) return;
        if (sandboxProc != null) return;
        if (sandboxHideAt > 0f && Time.realtimeSinceStartup >= sandboxHideAt)
        {
            sandboxBanner.SetActive(false);
            sandboxHideAt = -1f;
        }
    }

    private void OnApplicationQuit()
    {
        if (sandboxProc != null)
        {
            try { if (!sandboxProc.HasExited) sandboxProc.Kill(); } catch (Exception) { }
            try { sandboxProc.Dispose(); } catch (Exception) { }
            sandboxProc = null;
        }
    }

    // ---- capture ------------------------------------------------------------------------

    private IEnumerator Snap(string dir, string file)
    {
        for (int k = 0; k < 8; k++) yield return null;
        yield return new WaitForEndOfFrame();
        string path = Path.Combine(dir, file);
        ScreenCapture.CaptureScreenshot(path);
        float guard = Time.realtimeSinceStartup;
        while (Time.realtimeSinceStartup - guard < 10f)
        {
            if (File.Exists(path) && new FileInfo(path).Length > 0) break;
            yield return null;
        }
        yield return null;
    }

    private IEnumerator CaptureRoutine()
    {
        var dir = Path.Combine(Application.dataPath, "..", "capture_logdriven");
        if (Directory.Exists(dir)) Directory.Delete(dir, true);
        Directory.CreateDirectory(dir);
        SetMode(0);

        // 1) full film of the default scenario (seed_b6): same log_XX names as before
        var times = new List<float>();
        times.Add(0.45f);
        times.Add(1.30f);
        if (log != null && log.shots != null)
            foreach (var s in log.shots) times.Add(s.t0 + (s.layout == "summary" ? 4.4f : 3.0f));
        for (int i = 0; i < times.Count; i++)
        {
            fixedElapsed = times[i];
            yield return Snap(dir, "log_" + (i + 1).ToString("00") + "_" + times[i].ToString("0.0", CultureInfo.InvariantCulture) + "s.png");
        }

        // 2) every other scenario: first speech shot + summary shot
        for (int si = 0; si < scenarios.Count; si++)
        {
            if (si == curScn) continue;
            if (scenarios[si].fromSandbox) continue;
            ActivateScenario(si);
            if (log.shots == null || log.shots.Length == 0) continue;
            string id = log.meta.scenarioId;
            LogShot first = null;
            foreach (var s in log.shots) if (s.layout == "speech") { first = s; break; }
            if (first != null)
            {
                fixedElapsed = first.t0 + 3.0f;
                yield return Snap(dir, "scn_" + id + "_speech.png");
            }
            LogShot sum = log.shots[log.shots.Length - 1];
            fixedElapsed = sum.t0 + 4.4f;
            yield return Snap(dir, "scn_" + id + "_summary.png");
        }

        // 3) observer frames: default scenario at several rounds + two contrast scenarios
        ActivateScenario(0);
        fixedElapsed = -1f;
        SetMode(1);
        int[] picks = { 0, 2, 5, 7, 29 };
        for (int k = 0; k < picks.Length; k++)
        {
            obsRound = Mathf.Clamp(picks[k], 0, RoundsCount() - 1);
            obsPlaying = false; obsDirty = true;
            yield return Snap(dir, "obs_R" + (obsRound + 1).ToString("00") + ".png");
        }
        for (int si = 0; si < scenarios.Count; si++)
        {
            string id = scenarios[si].log.meta.scenarioId;
            if (id != "seq_k1" && id != "alt_k8") continue;
            ActivateScenario(si);
            obsRound = id == "seq_k1" ? 0 : 5;
            obsAgent = id == "seq_k1" ? "D-1" : "A-1";
            obsPlaying = false; obsDirty = true;
            yield return Snap(dir, "obs_" + id + "_R" + (obsRound + 1) + "_" + obsAgent + ".png");
        }
        Application.Quit();
    }

    // --sandbox-smoke: drives the real step-2 pipeline once (runner error path + one 30-round
    // re-run of the first scenario at seed 1 via scripts/sandbox_runner.py) and captures stills
    // into capture_sandbox/ plus sbx_summary.txt. Takes ~3.5 minutes (engine bound).
    private IEnumerator SandboxSmokeRoutine()
    {
        var dir = Path.Combine(Application.dataPath, "..", "capture_sandbox");
        if (Directory.Exists(dir)) Directory.Delete(dir, true);
        Directory.CreateDirectory(dir);
        var rep = new StringBuilder();
        rep.AppendLine("repo=" + (sandboxRepo ?? "null"));
        rep.AppendLine("scenarios=" + scenarios.Count + " cur=" + (LogScenarioId() ?? "-") + " captureMode=" + captureMode);
        SetMode(1);

        // 1) error path: invalid override must surface the runner's config error in the banner
        if (curScn >= 0)
        {
            StartSandboxJob(scenarios[curScn], "media_repetition=99");
            float guard = Time.realtimeSinceStartup;
            while (sandboxProc != null && Time.realtimeSinceStartup - guard < 40f)
            {
                PollSandbox(true);
                yield return null;
            }
            yield return new WaitForSecondsRealtime(0.3f);
            rep.AppendLine("err_state=" + sandboxState);
            rep.AppendLine("err_banner=" + (sandboxBannerText != null ? sandboxBannerText.text : ""));
            yield return Snap(dir, "sbx_01_error.png");
        }

        // 2) real re-run of the current scenario at seed + 1
        float t0 = Time.realtimeSinceStartup;
        TryStartSandboxRerun();
        yield return new WaitForSecondsRealtime(1.2f);
        rep.AppendLine("start_banner=" + (sandboxBannerText != null ? sandboxBannerText.text : ""));
        yield return Snap(dir, "sbx_02_start.png");
        bool mid = false;
        while (sandboxProc != null && Time.realtimeSinceStartup - t0 < 480f)
        {
            PollSandbox(true);
            if (!mid && sandboxProgress != null && sandboxProgress.stage == "run" && sandboxProgress.round >= 4)
            {
                mid = true;
                yield return Snap(dir, "sbx_03_progress.png");
            }
            yield return null;
        }
        PollSandbox(true);
        float wall = Time.realtimeSinceStartup - t0;
        rep.AppendLine("run_state=" + sandboxState + " wall=" + wall.ToString("0.0", CultureInfo.InvariantCulture));
        if (sandboxProgress != null)
            rep.AppendLine("progress: stage=" + sandboxProgress.stage + " id=" + sandboxProgress.scenarioId
                + " round=" + sandboxProgress.round + "/" + sandboxProgress.rounds
                + " elapsed=" + sandboxProgress.elapsed.ToString("0.0", CultureInfo.InvariantCulture)
                + " final=" + sandboxProgress.final.ToString("0.000000", CultureInfo.InvariantCulture)
                + " t50=" + sandboxProgress.t50 + " path=" + sandboxProgress.path);
        rep.AppendLine("done_banner=" + (sandboxBannerText != null ? sandboxBannerText.text : ""));
        rep.AppendLine("active=" + (LogScenarioId() ?? "-") + " scenarios=" + scenarios.Count + " curScn=" + curScn
            + " fromSandbox=" + (curScn >= 0 && curScn < scenarios.Count && scenarios[curScn].fromSandbox));
        yield return new WaitForSecondsRealtime(0.4f);
        yield return Snap(dir, "sbx_04_done_obs_R01.png");
        obsRound = Mathf.Min(5, Mathf.Max(0, RoundsCount() - 1));
        obsPlaying = false; obsDirty = true;
        yield return Snap(dir, "sbx_05_done_obs_R" + (obsRound + 1).ToString("00") + ".png");
        SetMode(0);
        LogShot first = null;
        if (log != null && log.shots != null)
            foreach (var s in log.shots) if (s.layout == "speech") { first = s; break; }
        fixedElapsed = (first != null ? first.t0 : 0f) + 3.0f;
        yield return Snap(dir, "sbx_06_done_film.png");
        fixedElapsed = -1f;
        foreach (var s in scenarios)
            rep.AppendLine("tab=" + s.log.meta.order + " " + s.log.meta.scenarioId + " short=" + s.log.meta.shortName
                + " seed=" + s.log.meta.seed + " title=" + s.log.meta.title + (s.fromSandbox ? " [sandbox]" : ""));
        File.WriteAllText(Path.Combine(dir, "sbx_summary.txt"), rep.ToString(), Encoding.UTF8);
        Application.Quit();
    }

    // --voice-smoke: step-4 pickup check. Expects a template-text sandbox scenario
    // runs/sandbox/scenario_voice_smoke.json plus its LLM-text version
    // runs/sandbox/jobs/voice_smoke_applied.json. Captures the first LLM-target speech shot, copies
    // the applied file over the live scenario, presses F2 (ReloadSandboxFromDisk) and captures the
    // same shot + the observer. Frames: capture_voice/vs_01_template.png, vs_02_llm.png, vs_03_obs.png.
    private IEnumerator VoiceSmokeRoutine()
    {
        var dir = Path.Combine(Application.dataPath, "..", "capture_voice");
        if (Directory.Exists(dir)) Directory.Delete(dir, true);
        Directory.CreateDirectory(dir);
        var rep = new StringBuilder();
        rep.AppendLine("repo=" + (sandboxRepo ?? "null"));
        rep.AppendLine("scenarios=" + scenarios.Count);
        string livePath = sandboxRepo != null ? Path.Combine(sandboxRepo, "runs", "sandbox", "scenario_voice_smoke.json") : "";
        string appliedPath = sandboxRepo != null ? Path.Combine(sandboxRepo, "runs", "sandbox", "jobs", "voice_smoke_applied.json") : "";
        int vi = ScenarioIndexById("voice_smoke");
        rep.AppendLine("voice_smoke_index=" + vi + " live=" + (livePath != "" && File.Exists(livePath))
            + " applied=" + (appliedPath != "" && File.Exists(appliedPath)));
        if (vi < 0 || string.IsNullOrEmpty(sandboxRepo) || !File.Exists(appliedPath))
        {
            rep.AppendLine("error=voice_smoke setup missing");
            File.WriteAllText(Path.Combine(dir, "vs_summary.txt"), rep.ToString(), Encoding.UTF8);
            Application.Quit();
            yield break;
        }
        SetMode(0);
        ActivateScenario(vi);
        yield return null;
        LogShot pick = null;
        LogMessage pickMsg = null;
        foreach (var s in log.shots)
        {
            if (s.layout != "speech") continue;
            LogMessage m;
            if (!messageById.TryGetValue(s.message_id, out m) || m == null) continue;
            bool target = m.kind == "rumor" || (m.kind == "comment" && m.visibility == "post");
            if (target) { pick = s; pickMsg = m; break; }
        }
        if (pick == null)
        {
            rep.AppendLine("error=no llm-target speech shot");
            File.WriteAllText(Path.Combine(dir, "vs_summary.txt"), rep.ToString(), Encoding.UTF8);
            Application.Quit();
            yield break;
        }
        string beforeText = pickMsg.text;
        fixedElapsed = pick.t0 + 3.0f;
        yield return new WaitForSecondsRealtime(0.3f);
        rep.AppendLine("shot=" + pick.shot_id + " msg=" + pick.message_id + " round=" + pick.round + " speaker=" + pick.speaker
            + " kind=" + pick.kind + "/" + pick.visibility);
        rep.AppendLine("before: text=" + beforeText + " | source=" + pickMsg.text_source + " | note=" + log.meta.textNote
            + " | layer=" + LayerDigest(log.meta.textLayer));
        rep.AppendLine("before: provenance=" + (provTextC != null ? provTextC.text : ""));
        yield return Snap(dir, "vs_01_template.png");

        // simulate the external voice run landing in runs/sandbox/, then pick it up with F2
        try { File.Copy(appliedPath, livePath, true); }
        catch (Exception exc) { rep.AppendLine("copy_error=" + exc.Message); }
        ReloadSandboxFromDisk();
        yield return new WaitForSecondsRealtime(0.4f);
        rep.AppendLine("after_f2: cur=" + (LogScenarioId() ?? "-") + " curScn=" + curScn + " scenarios=" + scenarios.Count);
        rep.AppendLine("banner=" + (sandboxBannerText != null ? sandboxBannerText.text : ""));
        fixedElapsed = pick.t0 + 3.0f;
        yield return Snap(dir, "vs_02_llm.png");
        LogMessage m2 = null;
        if (log != null) messageById.TryGetValue(pick.message_id, out m2);
        string afterText = m2 != null ? m2.text : "";
        if (m2 != null)
            rep.AppendLine("after: text=" + afterText + " | source=" + m2.text_source + " | note=" + log.meta.textNote
                + " | layer=" + LayerDigest(log.meta.textLayer));
        rep.AppendLine("after: provenance=" + (provTextC != null ? provTextC.text : ""));
        bool ok = m2 != null && m2.text_source == "llm" && afterText != beforeText
            && log.meta.textLayer != null && log.meta.textLayer.llm > 0 && log.meta.textLayer.template == 0;
        rep.AppendLine("pickup_ok=" + ok);

        SetMode(1);
        obsRound = Mathf.Clamp(pick.round_index, 0, Mathf.Max(0, RoundsCount() - 1));
        obsAgent = pick.speaker;
        obsPlaying = false; obsDirty = true;
        yield return new WaitForSecondsRealtime(0.3f);
        yield return Snap(dir, "vs_03_obs.png");
        rep.AppendLine("obs_round=" + obsRound + " obsAgent=" + obsAgent);
        foreach (var s in scenarios)
            rep.AppendLine("tab=" + s.log.meta.order + " " + s.log.meta.scenarioId + " short=" + s.log.meta.shortName
                + " seed=" + s.log.meta.seed + (s.fromSandbox ? " [sandbox]" : ""));
        File.WriteAllText(Path.Combine(dir, "vs_summary.txt"), rep.ToString(), Encoding.UTF8);
        Application.Quit();
    }

    private static string LayerDigest(LogTextLayer l)
    {
        if (l == null) return "null";
        return l.model + "/" + l.promptVersion + "/llm=" + l.llm + "/scen=" + l.scenario + "/tmpl=" + l.template + "/src=" + l.source;
    }

    // --video: step the timeline one frame at a time at 30 fps and render every frame
    // deterministically (Now reads fixedElapsed). Frames land in Build/capture_logdriven_video/frame_00000.png … for ffmpeg.
    private IEnumerator VideoRoutine()
    {
        const int fps = 30;
        var dir = Path.Combine(Application.dataPath, "..", "capture_logdriven_video");
        if (Directory.Exists(dir)) Directory.Delete(dir, true);
        Directory.CreateDirectory(dir);
        int frames = Mathf.RoundToInt(total * fps) + 1;
        for (int f = 0; f < frames; f++)
        {
            fixedElapsed = f / (float)fps;
            yield return null;
            yield return new WaitForEndOfFrame();
            string path = Path.Combine(dir, "frame_" + f.ToString("00000") + ".png");
            ScreenCapture.CaptureScreenshot(path);
            // CaptureScreenshot writes asynchronously; wait until the PNG has landed (non-zero and
            // no longer growing) before advancing the frame clock.
            float guard = Time.realtimeSinceStartup;
            long lastLen = -1;
            while (Time.realtimeSinceStartup - guard < 30f)
            {
                long len = File.Exists(path) ? new FileInfo(path).Length : 0;
                if (len > 0 && len == lastLen) break;
                lastLen = len;
                yield return null;
            }
        }
        Application.Quit();
    }
}
