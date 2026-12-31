using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;
using UnityEngine.UI;

// Mode 5 (场景): cast the round's agents into four venues by role (company → 公司会议室,
// engineer/analyst → 办公室, journalist/media → 街道, heavy_user/consumer → 住宅). Each round
// plays out one venue: the round's most important message picks the venue (自动跟随) or the
// user pins one. Agents stand or sit at fixed slots, an off-switch behaviour chip pops over
// agents that turned the feature off, wall screens show that venue's outlet message, the home
// TV tracks the behaviour counts, and a speech bubble types the venue's lead agent message.
// Everything is read from the scenario JSON (messages / rounds / meta.labels / meta.outlets /
// meta.packId); nothing is scripted.
public partial class LogDrivenDemo
{
    private const float StX = 105f, StY = 204f;
    private const float StW = 1170f;
    private const float StK = StW / 1920f;          // reference px (1920x1080) → venue-local px
    private const float StH = 1080f * StK;
    private const float StPanelX = 1295f, StPanelW = 520f, StPanelH = 732f;
    private const float StStepSeconds = 3.8f;
    private const int StMeet = 0, StOffice = 1, StStreet = 2, StHome = 3;
    private static readonly string[] StVenueNames = { "公司会议室", "办公室", "街道", "住宅" };
    private static readonly string[] StVenueBg = { "stage2_meeting_bg", "stage2_workplace_bg", "stage2_street_bg", "stage2_home_bg" };

    // state
    private bool stageMode;
    private bool stageSmoke;
    private GameObject stageRoot;
    private Image stageBtnImg;
    private Text stageBtnText;
    private RectTransform stageBtnRt;
    private int stageRound;
    private bool stagePlaying;
    private float stagePlayTimer;
    private float stageAnimT;
    private int stageVenue = StStreet;
    private bool stageFollow = true;
    private bool stageDirty = true;

    // venue widgets (built once)
    private readonly RectTransform[] stViewport = new RectTransform[4];
    private readonly RectTransform[] stProps = new RectTransform[4];
    private readonly RectTransform[] stActorsBack = new RectTransform[4];
    private readonly RectTransform[] stMid = new RectTransform[4];
    private readonly RectTransform[] stActorsFront = new RectTransform[4];
    private readonly RectTransform[] stOverlay = new RectTransform[4];
    private readonly Image[] stCaptionBg = new Image[4];
    private readonly Text[] stCaptionText = new Text[4];

    private class StScreen
    {
        public Image bandImg;
        public Text band, body, sub;
        public string empty;
        public int bodySize;
    }
    private readonly StScreen[] stScreens = new StScreen[4];

    // meeting wall sign overlay for non-default packs
    private GameObject stSignRoot;
    private Text stSignTitle;

    // home TV terminal
    private Text stHmBand, stHmNumOff, stHmNumOn, stHmLabOff, stHmLabOn, stHmNote;
    private GameObject stHmStats;
    private Image stHmBarImg;
    private float stHmBarFrac, stHmBarW = 372f;

    // right panel
    private Text stHeadTitle, stFollowLabel;
    private Image stFollowImg;
    private RectTransform stFollowRt;
    private readonly RectTransform[] stChipRts = new RectTransform[4];
    private readonly Image[] stChipImgs = new Image[4];
    private readonly Outline[] stChipEdges = new Outline[4];
    private readonly Text[] stChipName = new Text[4], stChipSub = new Text[4], stChipCnt = new Text[4], stChipBeh = new Text[4];
    private Text stBehLine, stMsgHeader, stMore, stEmpty;

    private class StRow
    {
        public GameObject root;
        public Image bg, swatch;
        public Text l1, l1r, l2, l3;
    }
    private readonly StRow[] stRows = new StRow[6];
    private readonly int[] stRowVenue = new int[6];

    // dynamic bubble / speaker of the current venue
    private RectTransform stBubbleRt;
    private Text stBubbleBody;
    private string stBubbleStr = "";
    private Vector2 stBubbleHome;
    private RectTransform stSpeakerRt;
    private Vector2 stSpeakerHome;
    private float stSpeakerBox;

    // sprite cache
    private readonly Dictionary<string, Sprite> stSprites = new Dictionary<string, Sprite>();

    // ---- stage data prep -----------------------------------------------------------------

    private class StageItem
    {
        public LogMessage msg;
        public int venue;
        public int pri;
        public bool board;
        public int seq;
    }

    private class StagePrep
    {
        public LogData logObj;
        public int rounds;
        public readonly Dictionary<string, string> agentRole = new Dictionary<string, string>();
        public readonly Dictionary<string, string> agentGroup = new Dictionary<string, string>();
        public readonly Dictionary<string, int> agentVenue = new Dictionary<string, int>();
        public List<string>[] cast = { new List<string>(), new List<string>(), new List<string>(), new List<string>() };
        public readonly Dictionary<string, string> outletKind = new Dictionary<string, string>();
        public readonly Dictionary<string, string> outletLabel = new Dictionary<string, string>();
        public readonly Dictionary<string, string> outletByKind = new Dictionary<string, string>();
        public string offKey = "", onKey = "";
        public int offTotal;
        public int[] offCount;
        public List<string>[] newlyOff;
        public List<StageItem>[] items;
        public LogMessage[] board;
        public LogMessage[] bubble;
        public int[] focus;
    }
    private StagePrep stPrep;

    private class StSlot
    {
        public float px, py, scale;
        public int sit;     // -1 standing front sprite, else sit_<sit> sheet
        public int dir;     // 0 back view, 2 front view (sit sheet rows)
        public bool back;   // drawn behind the mid layer (meeting table)
    }
    private static readonly StSlot[][] StSlots = BuildStSlots();

    private static StSlot[][] BuildStSlots()
    {
        StSlot S(float px, float py, float scale, int sit, int dir, bool back)
        {
            return new StSlot { px = px, py = py, scale = scale, sit = sit, dir = dir, back = back };
        }
        return new[]
        {
            // 0 会议室: presenter + 2 top seats (behind table) + 2 bottom seats (in front of table)
            new[] { S(960, 610, 1.45f, -1, 0, true), S(700, 635, 1.3f, 0, 2, true), S(1220, 635, 1.3f, 2, 2, true), S(700, 885, 1.3f, 1, 0, false), S(1220, 885, 1.3f, 4, 0, false) },
            // 1 办公室: 8 standing in the free lower floor
            new[] { S(330, 860, 1.35f, -1, 0, false), S(510, 860, 1.35f, -1, 0, false), S(690, 860, 1.35f, -1, 0, false), S(870, 860, 1.35f, -1, 0, false), S(1050, 860, 1.35f, -1, 0, false), S(1230, 860, 1.35f, -1, 0, false), S(1410, 860, 1.35f, -1, 0, false), S(1590, 860, 1.35f, -1, 0, false) },
            // 2 街道: 4 standing on the plaza lawn
            new[] { S(610, 765, 1.42f, -1, 0, false), S(765, 765, 1.42f, -1, 0, false), S(920, 765, 1.42f, -1, 0, false), S(1075, 765, 1.42f, -1, 0, false) },
            // 3 住宅: 4 standing on the rug in front of the TV
            new[] { S(720, 805, 1.6f, -1, 0, false), S(900, 805, 1.6f, -1, 0, false), S(1080, 805, 1.6f, -1, 0, false), S(1260, 805, 1.6f, -1, 0, false) },
        };
    }

    private static int StageVenueOfRole(string role)
    {
        switch (role)
        {
            case "company": return StMeet;
            case "engineer": case "analyst": case "scientist": case "expert": return StOffice;
            case "journalist": case "media": case "reviewer": case "blogger": return StStreet;
            case "heavy_user": case "consumer": case "user": return StHome;
        }
        return -1;
    }

    private static int StageVenueOfGroup(string gid)
    {
        switch (gid)
        {
            case "A": return StOffice;
            case "B": return StStreet;
            case "C": return StMeet;
            case "D": return StHome;
            case "E": return StOffice;
        }
        return StOffice;
    }

    private static int StageVenueOfOutlet(string kind)
    {
        switch (kind)
        {
            case "company": return StMeet;
            case "independent": return StOffice;
        }
        return StStreet;
    }

    private static bool IsOutletMsg(LogMessage m)
    {
        return m.kind == "media" || m.sender_role == "media";
    }

    private int StageVenueOfMessage(StagePrep p, LogMessage m)
    {
        if (IsOutletMsg(m))
        {
            string k;
            if (m.sender != null && p.outletKind.TryGetValue(m.sender, out k)) return StageVenueOfOutlet(k);
            return StStreet;
        }
        int v;
        if (m.sender != null && p.agentVenue.TryGetValue(m.sender, out v)) return v;
        return StageVenueOfGroup(GroupOf(m.sender));
    }

    private static int StagePriority(LogMessage m)
    {
        switch (m.kind)
        {
            case "action": return 6;
            case "media": return 5;
            case "question": return 4;
            case "debunk": case "prebunk": case "announcement": case "takedown": return 4;
            case "comment": return m.visibility == "post" ? 2 : 3;
            case "rumor": return m.channel == "private" ? 3 : 1;
        }
        return 2;
    }

    private string StOutletLabel(StagePrep p, string kind)
    {
        string id;
        if (p.outletByKind.TryGetValue(kind, out id))
        {
            string lbl;
            if (p.outletLabel.TryGetValue(id, out lbl)) return lbl;
        }
        switch (kind)
        {
            case "company": return "公司公告";
            case "independent": return "独立实验室";
        }
        return "媒体";
    }

    private void StageEnsurePrep()
    {
        if (stPrep != null && stPrep.logObj == log) return;
        var p = new StagePrep();
        p.logObj = log;
        var rounds = Rounds();
        p.rounds = rounds != null ? rounds.Length : 0;
        int R = Mathf.Max(1, p.rounds);
        p.offCount = new int[R];
        p.newlyOff = new List<string>[R];
        p.items = new List<StageItem>[R];
        p.board = new LogMessage[R * 4];
        p.bubble = new LogMessage[R * 4];
        p.focus = new int[R];
        for (int r = 0; r < R; r++) { p.newlyOff[r] = new List<string>(); p.items[r] = new List<StageItem>(); p.focus[r] = -1; }

        // outlets: the scenario's own meta.outlets, else the built-in smartwatch trio
        if (log != null && log.meta != null && log.meta.outlets != null && log.meta.outlets.Length > 0)
        {
            foreach (var o in log.meta.outlets)
            {
                if (o == null || string.IsNullOrEmpty(o.id)) continue;
                string k = string.IsNullOrEmpty(o.kind) ? "media" : o.kind;
                p.outletKind[o.id] = k;
                p.outletLabel[o.id] = string.IsNullOrEmpty(o.label) ? o.id : o.label;
                if (!p.outletByKind.ContainsKey(k)) p.outletByKind[k] = o.id;
            }
        }
        if (!p.outletByKind.ContainsKey("media"))
        {
            p.outletByKind["media"] = "tech_daily"; p.outletKind["tech_daily"] = "media"; p.outletLabel["tech_daily"] = "科技日报";
        }
        if (!p.outletByKind.ContainsKey("company"))
        {
            p.outletByKind["company"] = "company_blog"; p.outletKind["company_blog"] = "company"; p.outletLabel["company_blog"] = "公司公告";
        }
        if (!p.outletByKind.ContainsKey("independent"))
        {
            p.outletByKind["independent"] = "independent_lab"; p.outletKind["independent_lab"] = "independent"; p.outletLabel["independent_lab"] = "独立安全实验室";
        }

        bool haveAgents = rounds != null && rounds.Length > 0 && rounds[0] != null && rounds[0].agents != null;
        if (haveAgents)
        {
            foreach (var a in rounds[0].agents)
            {
                if (a == null || string.IsNullOrEmpty(a.id)) continue;
                p.agentRole[a.id] = a.role ?? "";
                p.agentGroup[a.id] = string.IsNullOrEmpty(a.group_id) ? GroupOf(a.id) : a.group_id;
            }
        }

        // behaviour keys observed in the data (stay excluded); pack labels only fill gaps
        var keys = new List<string>();
        if (rounds != null)
            foreach (var rd in rounds)
                if (rd != null && rd.agents != null)
                    foreach (var a in rd.agents)
                    {
                        string b = a.behavior;
                        if (!string.IsNullOrEmpty(b) && b != "stay" && !keys.Contains(b)) keys.Add(b);
                    }
        if (keys.Count < 2)
        {
            // pack-declared behaviour ids in their listed order, then any remaining labels
            var lab = log != null && log.meta != null ? log.meta.labels : null;
            if (lab != null && lab.behaviors != null)
                foreach (var it in lab.behaviors)
                    if (it != null && !string.IsNullOrEmpty(it.id) && it.id != "stay" && !keys.Contains(it.id)) keys.Add(it.id);
            if (keys.Count < 2)
                foreach (var kv in BehaviorLabels)
                    if (kv.Key != "stay" && !keys.Contains(kv.Key)) keys.Add(kv.Key);
        }
        var cnt = new Dictionary<string, int>();
        if (haveAgents)
            foreach (var a in rounds[0].agents)
            {
                string b = a.behavior;
                if (string.IsNullOrEmpty(b) || b == "stay") continue;
                int c; cnt.TryGetValue(b, out c); cnt[b] = c + 1;
            }
        if (keys.Count >= 2)
        {
            string bestOn = null; int bestC = -1;
            foreach (var k in keys) { int c; cnt.TryGetValue(k, out c); if (c > bestC) { bestC = c; bestOn = k; } }
            string bestOff = null; int bestOffC = int.MaxValue;
            foreach (var k in keys)
            {
                if (k == bestOn) continue;
                int c; cnt.TryGetValue(k, out c);
                if (c < bestOffC) { bestOffC = c; bestOff = k; }
            }
            p.onKey = bestOn ?? ""; p.offKey = bestOff ?? "";
        }
        bool two = !string.IsNullOrEmpty(p.offKey) && !string.IsNullOrEmpty(p.onKey) && p.offKey != p.onKey;

        if (haveAgents)
        {
            foreach (var a in rounds[0].agents)
            {
                if (a == null || string.IsNullOrEmpty(a.id) || p.agentVenue.ContainsKey(a.id)) continue;
                int v = StageVenueOfRole(p.agentRole[a.id]);
                if (v < 0) v = StageVenueOfGroup(p.agentGroup[a.id]);
                p.agentVenue[a.id] = v;
                p.cast[v].Add(a.id);
                if (two && (a.behavior == p.onKey || a.behavior == p.offKey)) p.offTotal++;
            }
        }
        foreach (var l in p.cast)
            l.Sort((x, y) => { int c = IdNum(x).CompareTo(IdNum(y)); return c != 0 ? c : string.CompareOrdinal(x, y); });

        if (two)
        {
            for (int r = 0; r < p.rounds; r++)
            {
                var rd = rounds[r];
                if (rd == null || rd.agents == null) continue;
                var nl = p.newlyOff[r];
                int oc = 0;
                foreach (var a in rd.agents)
                {
                    if (a == null || !p.agentVenue.ContainsKey(a.id)) continue;
                    if (a.behavior != p.offKey) continue;
                    oc++;
                    bool was = false;
                    if (r > 0)
                    {
                        var prev = AgentAt(rounds[r - 1], a.id);
                        was = prev != null && prev.behavior == p.offKey;
                    }
                    if (!was) nl.Add(a.id);
                }
                nl.Sort((x, y) => { int c = IdNum(x).CompareTo(IdNum(y)); return c != 0 ? c : string.CompareOrdinal(x, y); });
                p.offCount[r] = oc;
            }
        }

        // messages per round, sorted by importance
        if (log != null && log.messages != null)
        {
            int seq = 0;
            foreach (var m in log.messages)
            {
                if (m == null) continue;
                int ri = Mathf.Clamp(m.round - 1, 0, R - 1);
                var it = new StageItem
                {
                    msg = m,
                    venue = StageVenueOfMessage(p, m),
                    pri = StagePriority(m),
                    board = m.kind == "media",
                    seq = seq++,
                };
                p.items[ri].Add(it);
            }
        }
        for (int r = 0; r < R; r++)
        {
            var list = p.items[r];
            list.Sort((x, y) =>
            {
                int c = y.pri.CompareTo(x.pri);
                if (c != 0) return c;
                int ci = y.msg.influence.CompareTo(x.msg.influence);
                if (ci != 0) return ci;
                return x.seq.CompareTo(y.seq);
            });
            if (list.Count > 0) p.focus[r] = list[0].venue;
            foreach (var it in list)
            {
                if (it.board)
                {
                    if (p.board[r * 4 + it.venue] == null) p.board[r * 4 + it.venue] = it.msg;
                }
                else if (p.bubble[r * 4 + it.venue] == null) p.bubble[r * 4 + it.venue] = it.msg;
            }
        }
        stPrep = p;
    }

    // ---- sprites / helpers ---------------------------------------------------------------

    private static Vector2 StP(float px, float py)
    {
        return new Vector2(px * StK - StW * 0.5f, StH * 0.5f - py * StK);
    }

    private static Vector2 StSz(float pw, float ph)
    {
        return new Vector2(pw * StK, ph * StK);
    }

    private Sprite StSprite(string texName)
    {
        Sprite sp;
        if (stSprites.TryGetValue(texName, out sp)) return sp;
        var tex = Resources.Load<Texture2D>("Demo/" + texName);
        sp = tex == null ? null : Sprite.Create(tex, new Rect(0f, 0f, tex.width, tex.height), new Vector2(0.5f, 0.5f), 32f);
        stSprites[texName] = sp;
        return sp;
    }

    // 64x64 frame out of a 4-row sheet (sit_N.png), row = 3 - dir like the director's cut
    private Sprite StSheet(string texName, int dir)
    {
        string key = texName + "#" + dir;
        Sprite sp;
        if (stSprites.TryGetValue(key, out sp)) return sp;
        var tex = Resources.Load<Texture2D>("Demo/" + texName);
        if (tex == null) { stSprites[key] = null; return null; }
        sp = Sprite.Create(tex, new Rect(0f, (3 - Mathf.Clamp(dir, 0, 3)) * 64f, 64f, 64f), new Vector2(0.5f, 0.5f), 64f);
        stSprites[key] = sp;
        return sp;
    }

    private static string StSpriteGroup(string g)
    {
        if (string.IsNullOrEmpty(g)) return "A";
        char c = g[0];
        return (c >= 'A' && c <= 'E') ? g.Substring(0, 1) : "A";
    }

    // Top-left anchored child inside a full-size (StW x StH) layer.
    private RectTransform StTL(Transform parent, string name, float left, float top, float w, float h)
    {
        var go = new GameObject(name);
        go.transform.SetParent(parent, false);
        var rt = go.AddComponent<RectTransform>();
        rt.anchorMin = rt.anchorMax = new Vector2(0f, 1f);
        rt.pivot = new Vector2(0f, 1f);
        rt.anchoredPosition = new Vector2(left, -top);
        rt.sizeDelta = new Vector2(w, h);
        return rt;
    }

    private Image StPanel(Transform parent, string name, Color c, float left, float top, float w, float h)
    {
        var rt = StTL(parent, name, left, top, w, h);
        var img = rt.gameObject.AddComponent<Image>();
        img.sprite = white; img.color = c; img.raycastTarget = false;
        return img;
    }

    private Text StText(Transform parent, string name, string text, int size, Color c, TextAnchor align, float left, float top, float w, float h)
    {
        var rt = StTL(parent, name, left, top, w, h);
        var t = rt.gameObject.AddComponent<Text>();
        t.font = font; t.text = text; t.fontSize = size; t.color = c; t.alignment = align;
        t.fontStyle = FontStyle.Bold;
        t.horizontalOverflow = HorizontalWrapMode.Wrap;
        t.verticalOverflow = VerticalWrapMode.Overflow;
        t.raycastTarget = false;
        return t;
    }

    private RectTransform StLayer(Transform parent, string name)
    {
        var go = new GameObject(name);
        go.transform.SetParent(parent, false);
        var rt = go.AddComponent<RectTransform>();
        rt.anchorMin = rt.anchorMax = new Vector2(0.5f, 0.5f);
        rt.pivot = new Vector2(0.5f, 0.5f);
        rt.anchoredPosition = Vector2.zero;
        rt.sizeDelta = new Vector2(StW, StH);
        return rt;
    }

    private static void StClear(Transform t)
    {
        if (t == null) return;
        for (int i = t.childCount - 1; i >= 0; i--) Destroy(t.GetChild(i).gameObject);
    }

    private static string FitText(string s, float fs, float width)
    {
        if (string.IsNullOrEmpty(s)) return "";
        if (TextWidth(s, fs) <= width) return s;
        while (s.Length > 1 && TextWidth(s + "…", fs) > width) s = s.Substring(0, s.Length - 1);
        return s + "…";
    }

    private static string StageTag(LogMessage m)
    {
        switch (m.kind)
        {
            case "action": return "行动";
            case "media": return "媒体";
            case "question": return "追问";
            case "rumor": return "私聊";
            case "debunk": return "辟谣";
            case "prebunk": return "辟谣";
            case "announcement": return "公告";
            case "takedown": return "撤下";
            case "comment": return "公开";
        }
        return "消息";
    }

    private static string StageAtt(string sdqc)
    {
        switch (sdqc)
        {
            case "Support": return "支持";
            case "Deny": return "否认";
            case "Query": return "求证";
            case "Comment": return "评论";
        }
        return string.IsNullOrEmpty(sdqc) ? "评论" : sdqc;
    }

    private static string StageKindLine(LogMessage m)
    {
        switch (m.kind)
        {
            case "action": return "行动";
            case "media": return "媒体";
            case "question": return "追问";
            case "rumor": return m.channel == "private" ? "私下透露" : "私下转发";
            case "debunk": return "辟谣";
            case "prebunk": return "预先辟谣";
            case "announcement": return "公告";
            case "takedown": return "撤下热搜";
            case "comment": return m.visibility == "post" ? "公开发言" : "评论";
        }
        return string.IsNullOrEmpty(m.kind) ? "消息" : m.kind;
    }

    private string StSenderName(StagePrep p, LogMessage m)
    {
        if (IsOutletMsg(m))
        {
            string lbl;
            if (m.sender != null && p.outletLabel.TryGetValue(m.sender, out lbl)) return lbl;
            return string.IsNullOrEmpty(m.sender) ? "媒体" : m.sender;
        }
        return string.IsNullOrEmpty(m.sender) ? "" : PersonShort(m.sender);
    }

    private string StRoleLine(StagePrep p, LogMessage m)
    {
        if (IsOutletMsg(m)) return RoleLabel("media");
        string role = m.sender_role;
        if (string.IsNullOrEmpty(role) && m.sender != null && p.agentRole.ContainsKey(m.sender)) role = p.agentRole[m.sender];
        return RoleLabel(role);
    }

    // "科技记者1号 · 科技记者" for a person, just the outlet label when the role is already in the name.
    private string StNameRole(StagePrep p, LogMessage m)
    {
        string name = StSenderName(p, m);
        string role = RoleUnlessInName(name, StRoleLine(p, m));
        return role.Length > 0 ? name + " · " + role : name;
    }

    private static Color StageSwatch(StagePrep p, LogMessage m)
    {
        if (IsOutletMsg(m))
        {
            string k = null;
            if (m.sender != null) p.outletKind.TryGetValue(m.sender, out k);
            switch (k)
            {
                case "company": return new Color(0.22f, 0.36f, 0.60f);
                case "independent": return new Color(0.20f, 0.50f, 0.42f);
                default: return new Color(0.30f, 0.46f, 0.72f);
            }
        }
        return GroupColor(GroupOf(m.sender));
    }

    private string VenueCastLine(StagePrep p, int v)
    {
        var cast = p.cast[v];
        if (cast == null || cast.Count == 0) return "无角色";
        var sb = new StringBuilder();
        for (int gi = 0; gi < GroupIds.Length; gi++)
        {
            string gid = GroupIds[gi];
            int c = 0;
            foreach (var id in cast)
            {
                string g = p.agentGroup.ContainsKey(id) ? p.agentGroup[id] : GroupOf(id);
                if (g == gid) c++;
            }
            if (c == 0) continue;
            if (sb.Length > 0) sb.Append(" · ");
            sb.Append(gid).Append(" ").Append(GroupLabel(gid)).Append(" ").Append(c);
        }
        return sb.Length == 0 ? "无角色" : sb.ToString();
    }

    private static string JoinIds(List<string> ids, int max)
    {
        var sb = new StringBuilder();
        for (int i = 0; i < ids.Count && i < max; i++)
        {
            if (i > 0) sb.Append("、");
            sb.Append(PersonShort(ids[i]));
        }
        if (ids.Count > max) sb.Append("…");
        return sb.ToString();
    }

    // ---- static build --------------------------------------------------------------------

    private void BuildStageRoot()
    {
        var go = new GameObject("StageRoot");
        go.transform.SetParent(canvas.transform, false);
        var rt = go.AddComponent<RectTransform>();
        rt.anchorMin = Vector2.zero; rt.anchorMax = Vector2.one; rt.offsetMin = Vector2.zero; rt.offsetMax = Vector2.zero;
        stageRoot = go;
        PanelAtTL(stageRoot.transform, "VenueFrame", new Color(0.20f, 0.15f, 0.11f, 1f), StX - 4f, StY - 4f, StW + 8f, StH + 8f);
        for (int v = 0; v < 4; v++) BuildStageVenue(v);
        BuildStagePanel();
        go.SetActive(false);
    }

    private void BuildStageVenue(int v)
    {
        var vpGo = PanelAtTL(stageRoot.transform, "Venue" + v, new Color(0.10f, 0.12f, 0.14f, 1f), StX, StY, StW, StH);
        vpGo.AddComponent<RectMask2D>();
        var vp = (RectTransform)vpGo.transform;
        stViewport[v] = vp;

        var bgGo = new GameObject("Bg");
        bgGo.transform.SetParent(vp, false);
        var bgImg = bgGo.AddComponent<Image>();
        bgImg.sprite = StSprite(StVenueBg[v]);
        bgImg.color = Color.white;
        bgImg.raycastTarget = false;
        var bgRt = (RectTransform)bgGo.transform;
        bgRt.anchorMin = Vector2.zero; bgRt.anchorMax = Vector2.one; bgRt.offsetMin = Vector2.zero; bgRt.offsetMax = Vector2.zero;

        var props = StLayer(vp, "Props");
        stProps[v] = props;
        stActorsBack[v] = StLayer(vp, "ActorsBack");
        stMid[v] = StLayer(vp, "Mid");
        stActorsFront[v] = StLayer(vp, "ActorsFront");
        stOverlay[v] = StLayer(vp, "Overlay");

        if (v == StMeet)
        {
            stScreens[0] = StMakeScreen(props, "MeetScreen", 40f, 30f, 560f, 200f,
                new Color(0.12f, 0.31f, 0.48f, 1f), "本轮没有新的对外公告", 13);
            // wall sign: keep the painted one for the smartwatch pack, cover it for other packs
            stSignRoot = StPanel(props, "Sign", DarkPlate, 1340f * StK, 96f * StK, 365f * StK, 106f * StK).gameObject;
            var se = stSignRoot.AddComponent<Outline>();
            se.effectColor = GoldActive; se.effectDistance = new Vector2(2f, -2f); se.useGraphicAlpha = true;
            var s1 = StText(stSignRoot.transform, "L1", "内部沟通会 · 内部资料", 12, GoldLight, TextAnchor.MiddleCenter, 0f, 6f, 365f * StK, 20f);
            s1.horizontalOverflow = HorizontalWrapMode.Overflow;
            stSignTitle = StText(stSignRoot.transform, "L2", "", 11, new Color(1f, 0.94f, 0.80f, 1f), TextAnchor.UpperCenter, 8f, 28f, 365f * StK - 16f, 32f);
            stSignRoot.SetActive(false);

            var tableSp = StSprite("prop_ring_table");
            ImageNode(stMid[v], "RingTable", tableSp, Color.white, new Vector2(0.5f, 0f), StP(960f, 945f), StSz(900f, 244f));

            // static chairs for the four seats (filled bottom seats redraw their chair over the sitter)
            var chairSp = StSprite("prop_chair");
            for (int i = 1; i < StSlots[v].Length; i++)
            {
                var sl = StSlots[v][i];
                ImageNode(props, "SeatChair" + i, chairSp, Color.white, new Vector2(0.5f, 0f),
                    StP(sl.px, sl.py + (sl.dir == 2 ? 53f : 95f)), StSz(84f, 105f));
            }
        }
        else if (v == StOffice)
        {
            stScreens[1] = StMakeScreen(props, "OfficeBoard", 410f, 6f, 630f, 170f,
                new Color(0.16f, 0.40f, 0.36f, 1f), "本轮没有新的独立复核", 12);
        }
        else if (v == StStreet)
        {
            stScreens[2] = StMakeScreen(props, "StreetScreen", 336f, 26f, 360f, 252f,
                new Color(0.13f, 0.36f, 0.62f, 1f), "本轮没有新的媒体报道", 13);
        }
        else if (v == StHome)
        {
            ImageNode(props, "Tv", StSprite("prop_thin_monitor"), Color.white, new Vector2(0.5f, 0f), StP(960f, 560f), StSz(780f, 456f));
            var scr = StPanel(props, "HmScreen", new Color(0.93f, 0.95f, 0.96f, 1f), 632f * StK, 140f * StK, 654f * StK, 263f * StK);
            float sw = 654f * StK, sh = 263f * StK;
            var band = StPanel(scr.transform, "Band", new Color(0.13f, 0.36f, 0.62f, 1f), 0f, 0f, sw, 26f);
            stHmBand = StText(band.transform, "T", "家庭终端 · 设备状态", 14, Color.white, TextAnchor.MiddleLeft, 8f, 1f, sw - 16f, 24f);
            stHmBand.horizontalOverflow = HorizontalWrapMode.Overflow;

            var stats = StTL(scr.transform, "Stats", 0f, 0f, sw, sh);
            stHmStats = stats.gameObject;
            stHmNumOff = StText(stats, "NOff", "0", 40, new Color(0.14f, 0.42f, 0.26f, 1f), TextAnchor.MiddleCenter, 6f, 28f, sw * 0.48f, 46f);
            stHmLabOff = StText(stats, "LOff", "", 13, new Color(0.14f, 0.42f, 0.26f, 1f), TextAnchor.MiddleCenter, 6f, 74f, sw * 0.48f, 18f);
            StPanel(stats, "Div", new Color(0.78f, 0.81f, 0.84f, 1f), sw * 0.5f - 1f, 34f, 2f, 60f);
            stHmNumOn = StText(stats, "NOn", "0", 40, new Color(0.18f, 0.40f, 0.70f, 1f), TextAnchor.MiddleCenter, sw * 0.52f, 28f, sw * 0.46f, 46f);
            stHmLabOn = StText(stats, "LOn", "", 13, new Color(0.18f, 0.40f, 0.70f, 1f), TextAnchor.MiddleCenter, sw * 0.52f, 74f, sw * 0.46f, 18f);
            StPanel(stats, "BarBg", new Color(0.80f, 0.83f, 0.86f, 1f), 14f, 106f, stHmBarW, 10f);
            stHmBarImg = StPanel(stats, "BarFill", new Color(0.20f, 0.50f, 0.34f, 1f), 14f, 106f, 0f, 10f);
            stHmNote = StText(scr.transform, "Note", "", 12, Ink, TextAnchor.MiddleLeft, 12f, 124f, sw - 20f, 32f);
        }

        // caption chip (bottom-left of the viewport, above the layers)
        var capGo = PanelAtTL(vp, "Caption", new Color(0.12f, 0.09f, 0.07f, 0.80f), 12f, StH - 38f, 300f, 26f);
        stCaptionBg[v] = capGo.GetComponent<Image>();
        stCaptionText[v] = TextAtTL(capGo.transform, "T", "", 13, GoldLight, TextAnchor.MiddleLeft, 10f, 3f, 280f, 20f);
        stCaptionText[v].horizontalOverflow = HorizontalWrapMode.Overflow;
    }

    private StScreen StMakeScreen(Transform parent, string name, float px, float py, float pw, float ph, Color bandCol, string empty, int bodySize)
    {
        float l = px * StK, t = py * StK, w = pw * StK, h = ph * StK;
        var bg = StPanel(parent, name, new Color(0.99f, 0.97f, 0.92f, 0.98f), l, t, w, h);
        var e = bg.gameObject.AddComponent<Outline>();
        e.effectColor = new Color(0.10f, 0.08f, 0.07f, 1f);
        e.effectDistance = new Vector2(2f, -2f);
        e.useGraphicAlpha = true;
        var s = new StScreen { empty = empty, bodySize = bodySize };
        const float pad = 6f;
        var band = StPanel(bg.transform, "Band", bandCol, pad, pad, w - pad * 2f, 22f);
        s.bandImg = band;
        s.band = StText(band.transform, "T", "", 13, Color.white, TextAnchor.MiddleLeft, 8f, 1f, w - pad * 2f - 16f, 20f);
        s.band.horizontalOverflow = HorizontalWrapMode.Overflow;
        s.body = StText(bg.transform, "Body", "", bodySize, Ink, TextAnchor.UpperLeft, pad + 4f, pad + 25f, w - pad * 2f - 8f, h - pad * 2f - 25f - 34f);
        s.body.lineSpacing = 0.95f;
        s.sub = StText(bg.transform, "Sub", "", 11, MutedInk, TextAnchor.LowerLeft, pad + 4f, h - pad - 34f, w - pad * 2f - 8f, 34f);
        s.sub.lineSpacing = 0.95f;
        return s;
    }

    private void BuildStagePanel()
    {
        var pan = PanelAtTL(stageRoot.transform, "StagePanel", Parchment, StPanelX, StY, StPanelW, StPanelH);
        var pe = pan.AddComponent<Outline>();
        pe.effectColor = Brown; pe.effectDistance = new Vector2(3f, -3f); pe.useGraphicAlpha = true;
        var t = pan.transform;

        stHeadTitle = TextAtTL(t, "Head", "本轮动态", 20, Ink, TextAnchor.MiddleLeft, 18f, 8f, 300f, 28f);
        stHeadTitle.horizontalOverflow = HorizontalWrapMode.Overflow;

        var fc = PanelAtTL(t, "FollowChip", CellNormal, 384f, 8f, 122f, 30f);
        var fce = fc.AddComponent<Outline>();
        fce.effectColor = Brown; fce.effectDistance = new Vector2(1.5f, -1.5f); fce.useGraphicAlpha = true;
        stFollowRt = (RectTransform)fc.transform;
        stFollowImg = fc.GetComponent<Image>();
        stFollowLabel = TextAtTL(fc.transform, "L", "跟随焦点：开", 13, Ink, TextAnchor.MiddleCenter, 0f, 2f, 122f, 26f);
        stFollowLabel.horizontalOverflow = HorizontalWrapMode.Overflow;

        for (int v = 0; v < 4; v++)
        {
            float x = (v % 2 == 0) ? 14f : 264f;
            float y = 46f + (v / 2) * 90f;
            var chip = PanelAtTL(t, "VenChip" + v, CellNormal, x, y, 242f, 84f);
            var ce = chip.AddComponent<Outline>();
            ce.effectColor = Brown; ce.effectDistance = new Vector2(2f, -2f); ce.useGraphicAlpha = true;
            stChipRts[v] = (RectTransform)chip.transform;
            stChipImgs[v] = chip.GetComponent<Image>();
            stChipEdges[v] = ce;
            stChipName[v] = TextAtTL(chip.transform, "N", StVenueNames[v], 16, Ink, TextAnchor.MiddleLeft, 10f, 5f, 140f, 24f);
            stChipCnt[v] = TextAtTL(chip.transform, "C", "", 12, MutedInk, TextAnchor.MiddleRight, 110f, 8f, 122f, 20f);
            stChipSub[v] = TextAtTL(chip.transform, "G", "", 12, RoleInk, TextAnchor.MiddleLeft, 10f, 30f, 224f, 20f);
            stChipBeh[v] = TextAtTL(chip.transform, "B", "", 12, new Color(0.14f, 0.38f, 0.25f, 1f), TextAnchor.MiddleLeft, 10f, 54f, 224f, 20f);
            stChipSub[v].horizontalOverflow = HorizontalWrapMode.Overflow;
            stChipBeh[v].horizontalOverflow = HorizontalWrapMode.Overflow;
        }

        stBehLine = TextAtTL(t, "BehLine", "", 15, Ink, TextAnchor.MiddleLeft, 18f, 230f, 484f, 24f);
        stBehLine.horizontalOverflow = HorizontalWrapMode.Overflow;
        PanelAtTL(t, "Divider", new Color(0.86f, 0.80f, 0.68f, 1f), 18f, 258f, 484f, 2f);

        stMsgHeader = TextAtTL(t, "MsgHead", "本轮消息", 16, Ink, TextAnchor.MiddleLeft, 18f, 262f, 220f, 24f);
        stMsgHeader.horizontalOverflow = HorizontalWrapMode.Overflow;
        var sortT = TextAtTL(t, "MsgSort", "按重要度排序 · 点行切换场馆", 12, MutedInk, TextAnchor.MiddleRight, 240f, 266f, 262f, 20f);
        sortT.horizontalOverflow = HorizontalWrapMode.Overflow;

        for (int i = 0; i < stRows.Length; i++)
        {
            var row = new StRow();
            row.root = PanelAtTL(t, "Row" + i, RowPaper, 14f, 286f + i * 67f, 492f, 64f);
            var rt = row.root.transform;
            row.bg = row.root.GetComponent<Image>();
            row.swatch = PanelAtTL(rt, "Sw", Color.white, 0f, 0f, 5f, 64f).GetComponent<Image>();
            row.l1 = TextAtTL(rt, "L1", "", 14, Ink, TextAnchor.MiddleLeft, 12f, 3f, 300f, 20f);
            row.l1r = TextAtTL(rt, "L1R", "", 12, MutedInk, TextAnchor.MiddleRight, 300f, 5f, 184f, 18f);
            row.l2 = TextAtTL(rt, "L2", "", 13, RowInk, TextAnchor.MiddleLeft, 12f, 23f, 470f, 18f);
            row.l3 = TextAtTL(rt, "L3", "", 12, MutedInk, TextAnchor.MiddleLeft, 12f, 42f, 470f, 17f);
            row.l1.horizontalOverflow = HorizontalWrapMode.Overflow;
            row.l1r.horizontalOverflow = HorizontalWrapMode.Overflow;
            row.l2.horizontalOverflow = HorizontalWrapMode.Overflow;
            row.l3.horizontalOverflow = HorizontalWrapMode.Overflow;
            stRows[i] = row;
            stRowVenue[i] = -1;
        }
        stMore = TextAtTL(t, "More", "", 12, MutedInk, TextAnchor.MiddleLeft, 18f, 692f, 484f, 18f);
        stMore.horizontalOverflow = HorizontalWrapMode.Overflow;
        stEmpty = TextAtTL(t, "Empty", "本轮没有消息", 15, MutedInk, TextAnchor.MiddleCenter, 18f, 420f, 484f, 30f);
        stEmpty.gameObject.SetActive(false);
    }

    // ---- mode plumbing -------------------------------------------------------------------

    private void StageOnScenarioActivated()
    {
        stPrep = null;
        stageRound = 0;
        stagePlaying = false;
        stagePlayTimer = 0f;
        stageFollow = true;
        stageVenue = StStreet;
        stageAnimT = 0f;
        if (stageRoot != null && stageRoot.activeSelf) StageRefresh();
    }

    private void OnEnterStageMode()
    {
        if (stageRoot == null) return;
        stagePlaying = false;
        stagePlayTimer = 0f;
        stageDirty = true;
        StageRefresh();
    }

    private void StageReset()
    {
        stageRound = 0;
        stagePlaying = false;
        stagePlayTimer = 0f;
        stageFollow = true;
        StageRefresh();
    }

    private void StageSetRound(int r)
    {
        int n = Mathf.Max(1, RoundsCount());
        r = Mathf.Clamp(r, 0, n - 1);
        if (r == stageRound) return;
        stageRound = r;
        stagePlayTimer = 0f;
        StageRefresh();
    }

    private void StageSelectVenue(int v)
    {
        stageFollow = false;
        if (v == stageVenue && stageAnimT > 0.5f) { StageRefresh(); return; }
        stageVenue = Mathf.Clamp(v, 0, 3);
        StageRefresh();
    }

    private void StageCycleVenue(int d)
    {
        stageFollow = false;
        stageVenue = ((stageVenue + d) % 4 + 4) % 4;
        StageRefresh();
    }

    private bool HandleStageClick(Vector2 sp)
    {
        if (stFollowRt != null && RectTransformUtility.RectangleContainsScreenPoint(stFollowRt, sp, null))
        {
            stageFollow = !stageFollow;
            if (stageFollow) stagePlayTimer = 0f;
            StageRefresh();
            return true;
        }
        for (int v = 0; v < 4; v++)
            if (stChipRts[v] != null && RectTransformUtility.RectangleContainsScreenPoint(stChipRts[v], sp, null)) { StageSelectVenue(v); return true; }
        for (int i = 0; i < stRows.Length; i++)
        {
            var row = stRows[i];
            if (row.root.activeSelf && RectTransformUtility.RectangleContainsScreenPoint((RectTransform)row.root.transform, sp, null))
            {
                if (stRowVenue[i] >= 0) StageSelectVenue(stRowVenue[i]);
                return true;
            }
        }
        return false;
    }

    private void PumpStage()
    {
        if (stageRoot == null) return;
        StageEnsurePrep();
        if (!captureMode)
        {
            stageAnimT += Time.deltaTime;
            if (stagePlaying)
            {
                stagePlayTimer += Time.deltaTime;
                if (stagePlayTimer >= StStepSeconds)
                {
                    stagePlayTimer = 0f;
                    int n = Mathf.Max(1, RoundsCount());
                    if (stageRound < n - 1) { stageRound++; StageRefresh(); }
                    else stagePlaying = false;
                }
            }
        }
        if (stageDirty) StageRefresh();
        StageDrive();
    }

    // ---- per-round refresh ---------------------------------------------------------------

    private void StageRefresh()
    {
        if (stageRoot == null) return;
        if (log == null) return;
        StageEnsurePrep();
        var p = stPrep;
        int n = Mathf.Max(1, p.rounds);
        stageRound = Mathf.Clamp(stageRound, 0, n - 1);
        int r = stageRound;
        if (stageFollow && p.focus[r] >= 0) stageVenue = p.focus[r];
        stageVenue = Mathf.Clamp(stageVenue, 0, 3);
        stageAnimT = 0f;
        stageDirty = false;

        // wall screens (meeting / office / street)
        for (int v = 0; v < 3; v++)
        {
            var s = stScreens[v];
            if (s == null) continue;
            string kind = v == StMeet ? "company" : (v == StOffice ? "independent" : "media");
            string bandTitle = StOutletLabel(p, kind) + (v == StMeet ? " · 公告栏" : (v == StOffice ? " · 复核公告" : " · 快讯"));
            var bm = p.board[r * 4 + v];
            if (bm != null)
            {
                s.band.text = bandTitle;
                string body = string.IsNullOrEmpty(bm.text) ? (bm.template_text ?? "") : bm.text;
                s.body.text = body;
                s.body.color = Ink;
                string sub = "第 " + (r + 1) + " 轮 · 送达 " + bm.recipients + " 人";
                if (bm.recipients > 1 && !string.IsNullOrEmpty(bm.top_recipient))
                    sub += "\n最大变化 " + Signed3(bm.max_delta) + " → " + bm.top_recipient
                        + "（" + F2(bm.top_belief_before) + " → " + F2(bm.top_belief_after) + "）";
                s.sub.text = sub;
            }
            else
            {
                s.band.text = bandTitle;
                s.body.text = s.empty;
                s.body.color = new Color(0.52f, 0.48f, 0.42f, 1f);
                s.sub.text = "";
            }
        }
        StageRefreshHome(p, r);

        bool customPack = log.meta != null && !string.IsNullOrEmpty(log.meta.packId) && log.meta.packId != "smartwatch_privacy";
        if (stSignRoot != null && stSignRoot.activeSelf != customPack) stSignRoot.SetActive(customPack);
        if (customPack && stSignTitle != null) stSignTitle.text = FitText(log.meta.title ?? "", 11f, 206f);

        for (int v = 0; v < 4; v++)
        {
            if (stViewport[v] != null && stViewport[v].gameObject.activeSelf != (v == stageVenue))
                stViewport[v].gameObject.SetActive(v == stageVenue);
            StClear(stActorsBack[v]);
            StClear(stActorsFront[v]);
            StClear(stOverlay[v]);
            StageUpdateCaption(p, r, v);
        }
        stBubbleRt = null; stBubbleBody = null; stBubbleStr = ""; stBubbleHome = Vector2.zero;
        stSpeakerRt = null; stSpeakerHome = Vector2.zero; stSpeakerBox = 0f;

        StageBuildActors(p, r, stageVenue);
        StageRefreshPanel(p, r);
        RefreshStrip(r);
        RefreshRail(r);
        RefreshStageBadge();
    }

    private void StageRefreshHome(StagePrep p, int r)
    {
        bool two = p.offTotal > 0 && !string.IsNullOrEmpty(p.offKey) && !string.IsNullOrEmpty(p.onKey) && p.offKey != p.onKey;
        if (stHmBand != null) stHmBand.text = "家庭终端 · 设备状态 · 第 " + (r + 1) + " / " + Mathf.Max(1, p.rounds) + " 轮";
        if (stHmStats != null && stHmStats.activeSelf != two) stHmStats.SetActive(two);
        if (two)
        {
            int off = Mathf.Clamp(p.offCount[r], 0, p.offTotal);
            stHmNumOff.text = off.ToString(CultureInfo.InvariantCulture);
            stHmNumOn.text = (p.offTotal - off).ToString(CultureInfo.InvariantCulture);
            stHmLabOff.text = BehaviorLabel(p.offKey);
            stHmLabOn.text = BehaviorLabel(p.onKey);
            stHmBarFrac = p.offTotal > 0 ? (float)off / p.offTotal : 0f;
            var nl = p.newlyOff[r];
            if (nl != null && nl.Count > 0) stHmNote.text = "本轮新增：" + JoinIds(nl, 6) + "（+" + nl.Count + "）";
            else stHmNote.text = "本轮无新增";
        }
        else
        {
            stHmBarFrac = 0f;
            if (stHmNote != null) stHmNote.text = "本场景没有可切换行为的角色";
        }
    }

    private void StageUpdateCaption(StagePrep p, int r, int v)
    {
        var items = p.items[r];
        int vc = 0;
        if (items != null) foreach (var it in items) if (it.venue == v) vc++;
        string text = StVenueNames[v] + " · 本轮 " + vc + " 条";
        bool two = p.offTotal > 0 && !string.IsNullOrEmpty(p.offKey) && !string.IsNullOrEmpty(p.onKey) && p.offKey != p.onKey;
        if (v == StHome)
        {
            if (two) text += " · " + BehaviorLabel(p.offKey) + " " + p.offCount[r] + "/" + p.offTotal;
        }
        else
        {
            var bm = p.board[r * 4 + v];
            string kind = v == StMeet ? "company" : (v == StOffice ? "independent" : "media");
            text += bm != null ? " · 屏幕：" + StOutletLabel(p, kind) : " · 屏幕空";
        }
        float w = TextWidth(text, 13f) + 26f;
        if (stCaptionBg[v] != null) stCaptionBg[v].rectTransform.sizeDelta = new Vector2(w, 26f);
        if (stCaptionText[v] != null)
        {
            stCaptionText[v].text = text;
            stCaptionText[v].rectTransform.sizeDelta = new Vector2(w - 8f, 20f);
        }
    }

    private List<string> StagePickActors(StagePrep p, int r, int v, int max, string speaker)
    {
        var ids = new List<string>();
        var cast = p.cast[v];
        if (cast == null || cast.Count == 0) return ids;
        if (!string.IsNullOrEmpty(speaker)) ids.Add(speaker);
        var newly = p.newlyOff[r];
        if (newly != null && max > 1)
            foreach (var id in newly)
            {
                if (ids.Count >= max) break;
                int av;
                if (p.agentVenue.TryGetValue(id, out av) && av == v && !ids.Contains(id)) ids.Add(id);
            }
        var round = ScenarioRound(r);
        var rest = new List<string>();
        foreach (var id in cast) if (!ids.Contains(id)) rest.Add(id);
        rest.Sort((a, b) =>
        {
            var sa = AgentAt(round, a);
            var sb = AgentAt(round, b);
            float ba = sa != null ? sa.belief : 0f, bb = sb != null ? sb.belief : 0f;
            int c = bb.CompareTo(ba);
            return c != 0 ? c : IdNum(a).CompareTo(IdNum(b));
        });
        for (int k = 0; k < rest.Count && ids.Count < max; k++) ids.Add(rest[k]);
        return ids;
    }

    private void StageBuildActors(StagePrep p, int r, int v)
    {
        var slots = StSlots[v];
        var bm = p.bubble[r * 4 + v];
        string speaker = null;
        if (bm != null && !string.IsNullOrEmpty(bm.sender))
        {
            int sv;
            if (p.agentVenue.TryGetValue(bm.sender, out sv) && sv == v) speaker = bm.sender;
        }
        var ids = StagePickActors(p, r, v, slots.Length, speaker);
        var round = ScenarioRound(r);
        var newly = p.newlyOff[r];
        bool two = p.offTotal > 0 && !string.IsNullOrEmpty(p.offKey) && !string.IsNullOrEmpty(p.onKey) && p.offKey != p.onKey;
        for (int i = 0; i < ids.Count && i < slots.Length; i++)
        {
            var slot = slots[i];
            string id = ids[i];
            string g = p.agentGroup.ContainsKey(id) ? p.agentGroup[id] : GroupOf(id);
            Transform layer = slot.back ? stActorsBack[v] : stActorsFront[v];
            Vector2 pos = StP(slot.px, slot.py);
            float box = 128f * slot.scale * StK;
            if (slot.sit < 0)
            {
                var img = ImageNode(layer, "A_" + id, StSprite("agent_" + StSpriteGroup(g) + "_front"), Color.white,
                    new Vector2(0.5f, 0.5f), pos, new Vector2(box, box));
                if (speaker != null && id == speaker)
                {
                    stSpeakerRt = img.rectTransform;
                    stSpeakerHome = pos;
                    stSpeakerBox = box;
                }
            }
            else
            {
                Vector2 chairSz = StSz(84f, 105f);
                if (slot.dir == 2)
                    ImageNode(layer, "Chair", StSprite("prop_chair"), Color.white, new Vector2(0.5f, 0f), StP(slot.px, slot.py + 53f), chairSz);
                ImageNode(layer, "A_" + id, StSheet("sit_" + slot.sit, slot.dir), Color.white, new Vector2(0.5f, 0.5f), pos, new Vector2(box, box));
                if (slot.dir == 0)
                    ImageNode(layer, "Chair", StSprite("prop_chair"), Color.white, new Vector2(0.5f, 0f), StP(slot.px, slot.py + 95f), chairSz);
            }
            if (two)
            {
                var st = AgentAt(round, id);
                if (st != null && st.behavior == p.offKey)
                {
                    bool fresh = newly != null && newly.Contains(id);
                    string text = BehaviorLabel(p.offKey) + (fresh ? " · 本轮" : "");
                    float cw = TextWidth(text, 12f) + 16f;
                    Vector2 cpos = pos + new Vector2(0f, 0.2656f * box + 15f);
                    var chip = Panel(stOverlay[v], "Chip", new Color(0.14f, 0.38f, 0.25f, 0.96f), cpos, new Vector2(cw, 22f));
                    var ce = chip.AddComponent<Outline>();
                    ce.effectColor = fresh ? GoldActive : new Color(0.08f, 0.22f, 0.14f, 1f);
                    ce.effectDistance = fresh ? new Vector2(2f, -2f) : new Vector2(1.5f, -1.5f);
                    ce.useGraphicAlpha = true;
                    TextNode(chip.transform, "T", text, 12, Color.white, TextAnchor.MiddleCenter,
                        new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(cw, 20f), false);
                }
            }
        }

        // speech bubble for this venue's lead agent message
        if (bm != null)
        {
            string body = string.IsNullOrEmpty(bm.text) ? (bm.template_text ?? "") : bm.text;
            if (!string.IsNullOrEmpty(body))
            {
                string role = StRoleLine(p, bm);
                string name = StSenderName(p, bm);
                role = RoleUnlessInName(name, role);
                string att = StageAtt(bm.sdqc);
                string tag = StageTag(bm);
                const int fs = 22;
                float headerW = 30f + 46f + 8f + TextWidth(name, 26f) + 6f + TextWidth(role, 16f) + 8f + TextWidth(att, 18f) + 18f + 24f;
                float want = Mathf.Max(headerW + 16f, TextWidth(body, fs) + 30f + 24f + 14f);
                float width = Mathf.Clamp(want, 320f, Mathf.Min(540f, StW - 24f));
                int lines = LineCount(body, fs, width - 54f);
                float lineH = Mathf.Ceil(fs * 1.24f);
                float bh = Mathf.Max(12f + 32f + 4f + lines * lineH + 14f, 122f);
                Vector2 home;
                if (stSpeakerRt != null)
                {
                    float sx = stSpeakerHome.x, sy = stSpeakerHome.y;
                    float hx = sx + stSpeakerBox * 0.5f - 6f + width * 0.5f;
                    if (hx + width * 0.5f > StW * 0.5f - 8f) hx = sx - stSpeakerBox * 0.5f + 6f - width * 0.5f;
                    float minX = -StW * 0.5f + width * 0.5f + 8f, maxX = StW * 0.5f - width * 0.5f - 8f;
                    if (hx < minX) hx = minX;
                    if (hx > maxX) hx = maxX;
                    // float above the speaker's head: bottom edge clears the behaviour chip
                    float hy = sy + stSpeakerBox * 0.2656f + 30f + bh * 0.5f;
                    float minY = -StH * 0.5f + bh * 0.5f + 8f, maxY = StH * 0.5f - bh * 0.5f - 8f;
                    if (hy < minY) hy = minY;
                    if (hy > maxY) hy = Mathf.Max(minY, maxY);
                    home = new Vector2(hx, hy);
                }
                else
                {
                    home = new Vector2(0f, StH * 0.5f - bh * 0.5f - 12f);
                }
                var b = MakeSpeech(stOverlay[v], tag, name, role, att, body, width, fs, home);
                stBubbleRt = b.rt;
                stBubbleBody = b.bodyText;
                stBubbleStr = body;
                stBubbleHome = home;
            }
        }
    }

    private void StageRefreshPanel(StagePrep p, int r)
    {
        int n = Mathf.Max(1, p.rounds);
        stHeadTitle.text = "第 " + (r + 1) + " / " + n + " 轮 · 本轮动态";
        stFollowLabel.text = stageFollow ? "跟随焦点：开" : "跟随焦点：关";
        stFollowImg.color = stageFollow ? GoldActive : CellNormal;
        stFollowLabel.color = stageFollow ? Color.white : Ink;
        bool two = p.offTotal > 0 && !string.IsNullOrEmpty(p.offKey) && !string.IsNullOrEmpty(p.onKey) && p.offKey != p.onKey;
        var items = p.items[r] ?? new List<StageItem>();
        var nl = p.newlyOff[r];
        for (int v = 0; v < 4; v++)
        {
            bool on = v == stageVenue;
            stChipImgs[v].color = on ? CellSelected : CellNormal;
            stChipEdges[v].effectColor = on ? GoldActive : Brown;
            float ed = on ? 2.5f : 2f;
            stChipEdges[v].effectDistance = new Vector2(ed, -ed);
            int vc = 0;
            foreach (var it in items) if (it.venue == v) vc++;
            stChipName[v].text = StVenueNames[v];
            stChipCnt[v].text = "本轮 " + vc + " 条";
            stChipSub[v].text = VenueCastLine(p, v);
            if (v == StHome && two)
                stChipBeh[v].text = BehaviorLabel(p.offKey) + " " + p.offCount[r] + " / " + p.offTotal + (nl != null && nl.Count > 0 ? " · 本轮 +" + nl.Count : "");
            else stChipBeh[v].text = "";
        }
        if (two)
        {
            string line = BehaviorLabel(p.offKey) + " " + p.offCount[r] + " / " + p.offTotal;
            if (nl != null && nl.Count > 0)
            {
                line += " · 本轮新增 " + JoinIds(nl, nl.Count) + "（+" + nl.Count + "）";
                for (int k = nl.Count - 1; k >= 1 && TextWidth(line, 15f) > 470f; k--)
                    line = BehaviorLabel(p.offKey) + " " + p.offCount[r] + " / " + p.offTotal + " · 本轮新增 " + JoinIds(nl, k) + "（+" + nl.Count + "）";
            }
            stBehLine.text = line;
            stBehLine.color = Ink;
        }
        else
        {
            stBehLine.text = "本场景没有可切换行为的角色";
            stBehLine.color = MutedInk;
        }
        stMsgHeader.text = "本轮消息 " + items.Count + " 条";
        for (int i = 0; i < stRows.Length; i++)
        {
            var row = stRows[i];
            if (i >= items.Count)
            {
                row.root.SetActive(false);
                stRowVenue[i] = -1;
                continue;
            }
            row.root.SetActive(true);
            var it = items[i];
            var m = it.msg;
            stRowVenue[i] = it.venue;
            row.bg.color = i == 0 ? CellSelected : (i % 2 == 1 ? RowPaperB : RowPaper);
            row.swatch.color = StageSwatch(p, m);
            string kindLbl = StageKindLine(m);
            row.l1.text = FitText(StNameRole(p, m) + " · " + kindLbl, 14f, 286f);
            row.l1r.text = "第 " + m.round + " 轮 · 送达 " + m.recipients;
            row.l2.text = FitText(m.text ?? "", 13f, 462f);
            row.l3.text = "影响 " + Signed3(m.influence) + " · 最大变化 " + Signed3(m.max_delta) + " → " + AgentName(m.top_recipient)
                + "（" + F2(m.top_belief_before) + "→" + F2(m.top_belief_after) + "）";
        }
        if (stEmpty != null)
        {
            bool show = items.Count == 0;
            if (stEmpty.gameObject.activeSelf != show) stEmpty.gameObject.SetActive(show);
        }
        if (stMore != null) stMore.text = items.Count > stRows.Length ? "另有 " + (items.Count - stRows.Length) + " 条未列出" : "";
    }

    private void RefreshStageBadge()
    {
        if (statusBadgeText == null) return;
        if (log == null || stPrep == null || stPrep.logObj != log) { statusBadgeText.text = "场景 · 放置角色"; return; }
        int n = Mathf.Max(1, stPrep.rounds);
        int r = Mathf.Clamp(stageRound, 0, n - 1);
        int cnt = stPrep.items[r] != null ? stPrep.items[r].Count : 0;
        statusBadgeText.text = "场景 · 第 " + (r + 1) + "/" + n + " 轮 · " + StVenueNames[Mathf.Clamp(stageVenue, 0, 3)] + " · " + cnt + " 条"
            + (stagePlaying ? " · 播放中" : "");
    }

    private void StageDrive()
    {
        float lt = stageAnimT;
        if (stBubbleRt != null)
        {
            float pop = PopScale(lt - 0.08f);
            stBubbleRt.localScale = new Vector3(pop, pop, 1f);
            stBubbleRt.anchoredPosition = stBubbleHome + new Vector2(0f, Mathf.Sin(lt * 2.4f) * 1.5f);
            if (stBubbleBody != null)
            {
                int len = stBubbleStr != null ? stBubbleStr.Length : 0;
                int vis = Mathf.FloorToInt((lt - 0.30f) / 0.035f);
                string cur = vis <= 0 ? "" : (vis >= len ? stBubbleStr : stBubbleStr.Substring(0, vis));
                if (stBubbleBody.text != cur) stBubbleBody.text = cur;
            }
        }
        if (stSpeakerRt != null)
            stSpeakerRt.anchoredPosition = stSpeakerHome + new Vector2(0f, Mathf.Sin(lt * 2.6f) * 1.2f);
        if (stHmBarImg != null)
        {
            float ep = EaseOut(Mathf.Clamp01((lt - 0.15f) / 0.55f));
            stHmBarImg.rectTransform.sizeDelta = new Vector2(stHmBarW * stHmBarFrac * ep, 10f);
        }
    }

    // ---- smoke fixture (--stage-smoke) ---------------------------------------------------

    private string StageDebugBubble()
    {
        if (string.IsNullOrEmpty(stBubbleStr)) return "none";
        return stBubbleStr.Length > 26 ? stBubbleStr.Substring(0, 26) + "…" : stBubbleStr;
    }

    private static void StCollectActors(Transform layer, List<string> names)
    {
        if (layer == null) return;
        for (int i = 0; i < layer.childCount; i++)
        {
            var ch = layer.GetChild(i);
            if (ch.name.StartsWith("A_")) names.Add(ch.name.Substring(2));
        }
    }

    private string StageDebugActors(int v)
    {
        var names = new List<string>();
        StCollectActors(stActorsBack[v], names);
        StCollectActors(stActorsFront[v], names);
        return names.Count == 0 ? "-" : string.Join(",", names.ToArray());
    }

    private string StageDebugBoard(int v)
    {
        var s = stScreens[v];
        if (s == null) return "-";
        return s.band.text + " ｜ " + (s.body.text ?? "");
    }

    private IEnumerator StageSmokeRoutine()
    {
        var dir = Path.Combine(Application.dataPath, "..", "capture_stage");
        if (Directory.Exists(dir)) Directory.Delete(dir, true);
        Directory.CreateDirectory(dir);
        var rep = new StringBuilder();
        rep.AppendLine("repo=" + (sandboxRepo ?? "null"));
        rep.AppendLine("scenarios=" + scenarios.Count + " cur=" + (LogScenarioId() ?? "-"));
        float t0 = Time.realtimeSinceStartup;
        yield return null;
        SetMode(4);
        StageEnsurePrep();
        rep.AppendLine("rounds=" + RoundsCount() + " agents=" + stPrep.agentVenue.Count + " offKey=" + stPrep.offKey
            + " onKey=" + stPrep.onKey + " offTotal=" + stPrep.offTotal);
        for (int v = 0; v < 4; v++) rep.AppendLine("cast[" + v + "]=" + string.Join(",", stPrep.cast[v].ToArray()));
        var tabs = new List<string>();
        for (int i = 0; i < tabText.Count; i++) tabs.Add(tabText[i].text);
        rep.AppendLine("tabs=" + string.Join(" | ", tabs.ToArray()));

        // R1 follow → focus venue
        stageFollow = true; stageRound = 0; stagePlaying = false; StageRefresh(); stageAnimT = 4f;
        rep.AppendLine("r1 focus=" + stPrep.focus[0] + " venue=" + stageVenue + " actors=" + StageDebugActors(stageVenue)
            + " bubble=" + StageDebugBubble() + " board=" + (stageVenue < 3 ? StageDebugBoard(stageVenue) : "-")
            + " badge=" + (statusBadgeText != null ? statusBadgeText.text : ""));
        yield return Snap(dir, "st_01_R1_focus.png");

        // R1 office: A-1 private leak
        stageFollow = false; stageVenue = StOffice; StageRefresh(); stageAnimT = 4f;
        rep.AppendLine("r1 office: actors=" + StageDebugActors(StOffice) + " bubble=" + StageDebugBubble()
            + " board=" + StageDebugBoard(1) + " cap=" + stCaptionText[StOffice].text);
        yield return Snap(dir, "st_02_R1_office.png");

        // R2 home: D-1 action, newly off
        stageRound = 1; stageVenue = StHome; StageRefresh(); stageAnimT = 4f;
        rep.AppendLine("r2 home: actors=" + StageDebugActors(StHome) + " bubble=" + StageDebugBubble()
            + " off=" + stPrep.offCount[1] + " newly=" + string.Join("、", stPrep.newlyOff[1].ToArray())
            + " note=" + (stHmNote != null ? stHmNote.text : "") + " offLab=" + (stHmLabOff != null ? stHmLabOff.text : "")
            + " onLab=" + (stHmLabOn != null ? stHmLabOn.text : "") + " cap=" + stCaptionText[StHome].text);
        yield return Snap(dir, "st_03_R2_home.png");

        // R2 meeting
        stageVenue = StMeet; StageRefresh(); stageAnimT = 4f;
        rep.AppendLine("r2 meet: actors=" + StageDebugActors(StMeet) + " board=" + StageDebugBoard(0) + " cap=" + stCaptionText[StMeet].text);
        yield return Snap(dir, "st_04_R2_meeting.png");

        // R2 street
        stageVenue = StStreet; StageRefresh(); stageAnimT = 4f;
        rep.AppendLine("r2 street: actors=" + StageDebugActors(StStreet) + " board=" + StageDebugBoard(2) + " cap=" + stCaptionText[StStreet].text);
        yield return Snap(dir, "st_05_R2_street.png");

        // R3 office: E-1 public query
        stageRound = 2; stageVenue = StOffice; StageRefresh(); stageAnimT = 4f;
        rep.AppendLine("r3 office: actors=" + StageDebugActors(StOffice) + " bubble=" + StageDebugBubble());
        yield return Snap(dir, "st_06_R3_office.png");

        // another library scenario (seq_k8) at a media-repeat round
        int si = ScenarioIndexById("seq_k8");
        if (si >= 0)
        {
            ActivateScenario(si);
            SetMode(4);
            stageFollow = false; stageVenue = StStreet; stageRound = Mathf.Min(5, Mathf.Max(0, RoundsCount() - 1));
            StageRefresh(); stageAnimT = 4f;
            rep.AppendLine("seqk8 R" + (stageRound + 1) + " street: actors=" + StageDebugActors(StStreet) + " board=" + StageDebugBoard(2));
            yield return Snap(dir, "st_07_seqk8_street.png");
            stageVenue = StOffice; StageRefresh(); stageAnimT = 4f;
            rep.AppendLine("seqk8 R" + (stageRound + 1) + " office: actors=" + StageDebugActors(StOffice) + " board=" + StageDebugBoard(1) + " bubble=" + StageDebugBubble());
            yield return Snap(dir, "st_08_seqk8_office.png");
        }

        // a scenario authored by a non-default pack (custom hackathon pack), if present
        int ci = -1;
        for (int i = 0; i < scenarios.Count; i++)
        {
            var mm = scenarios[i].log.meta;
            if (mm != null && !string.IsNullOrEmpty(mm.packId) && mm.packId != "smartwatch_privacy") { ci = i; break; }
        }
        rep.AppendLine("custom_pack=" + (ci >= 0 ? scenarios[ci].log.meta.scenarioId + " (" + scenarios[ci].log.meta.packId + ")" : "none (skipped)"));
        if (ci >= 0)
        {
            ActivateScenario(ci);
            SetMode(4);
            StageEnsurePrep();
            rep.AppendLine("custom: rounds=" + RoundsCount() + " offKey=" + stPrep.offKey + " onKey=" + stPrep.onKey + " offTotal=" + stPrep.offTotal
                + " cast=" + stPrep.cast[0].Count + "/" + stPrep.cast[1].Count + "/" + stPrep.cast[2].Count + "/" + stPrep.cast[3].Count);
            stageFollow = true; stageRound = 0; StageRefresh(); stageAnimT = 4f;
            rep.AppendLine("custom r1 venue=" + stageVenue + " actors=" + StageDebugActors(stageVenue) + " bubble=" + StageDebugBubble()
                + " board=" + (stageVenue < 3 ? StageDebugBoard(stageVenue) : "-") + " sign=" + (stSignRoot != null && stSignRoot.activeSelf ? stSignTitle.text : "bg"));
            yield return Snap(dir, "st_09_custom_R1.png");
            if (RoundsCount() > 1)
            {
                stageFollow = false; stageRound = 1; stageVenue = stPrep.focus[1] >= 0 ? stPrep.focus[1] : StMeet;
                StageRefresh(); stageAnimT = 4f;
                rep.AppendLine("custom r2 venue=" + stageVenue + " actors=" + StageDebugActors(stageVenue) + " bubble=" + StageDebugBubble()
                    + " board=" + (stageVenue < 3 ? StageDebugBoard(stageVenue) : "-") + " note=" + (stHmNote != null ? stHmNote.text : ""));
                yield return Snap(dir, "st_10_custom_R2.png");
            }
        }

        rep.AppendLine("wall=" + (Time.realtimeSinceStartup - t0).ToString("0.0", CultureInfo.InvariantCulture));
        foreach (var s in scenarios)
            rep.AppendLine("tab=" + s.log.meta.order + " " + s.log.meta.scenarioId + " short=" + s.log.meta.shortName
                + " seed=" + s.log.meta.seed + (s.fromSandbox ? " [sandbox]" : ""));
        File.WriteAllText(Path.Combine(dir, "st_summary.txt"), rep.ToString(), Encoding.UTF8);
        Application.Quit();
    }
}
