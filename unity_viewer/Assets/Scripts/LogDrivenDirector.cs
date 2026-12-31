using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;
using UnityEngine.UI;

// Mode 6 (导演): an eight-beat director's cut of the current scenario in the style of the
// storyboard demo: golden act plate, venue background, LPC sprites, a typed speech bubble with a
// yellow diamond marker, an outlet card and a five-group report card. Beats are picked from the
// scenario data (first outlet message, most-spread private rumour, user behaviour choices,
// reporter question, company reply, independent audit, the round the overall belief crosses 0.6,
// the endgame). Nothing is scripted: lines, states and numbers are read from the scenario JSON;
// switching the scenario rebuilds all eight beats, and missing beats show an empty-slot card.
public partial class LogDrivenDemo
{
    private const float DrX = StX, DrY = StY, DrW = StW, DrH = StH;
    private const float DrBeatSeconds = 6.5f;
    private const float DrOutletW = 808f;
    private const float DrBarW = 520f;

    // state
    private bool directorMode;
    private bool directorSmoke;
    private GameObject dirRoot;
    private Image directorBtnImg;
    private Text directorBtnText;
    private RectTransform directorBtnRt;
    private int drBeat;
    private bool drPlaying;
    private float drPlayTimer;
    private float drAnimT;
    private bool drDirty = true;
    private int drOption;
    private int drOptMsgIdx;

    // viewport widgets (built once)
    private Image drBg;
    private RectTransform drActors, drOverlay;
    private GameObject drPhasePlate;
    private RectTransform drPhasePlateRt, drPhaseTextRt;
    private Text drPhaseText, drPhaseSub, drCaptionText;
    private RectTransform drCaptionBgRt;

    private GameObject drOutletCard, drChoiceChip, drReportCard, drEmptyCard;
    private Image drOutletBand;
    private Text drOutletBandText, drOutletBody, drOutletSub, drChoiceText, drEmptyTitle, drEmptySubText;

    private Text drCardTitle, drCardSub, drCardFoot1, drCardFoot2, drCardFoot3;
    private readonly Image[] drCardFills = new Image[5];
    private readonly Text[] drCardLabels = new Text[5], drCardVals = new Text[5], drCardOps = new Text[5];
    private readonly float[] drCardMeans = new float[5];

    // right panel widgets
    private Text drHead, drDesc, drOptHead, drRowHead, drHint;
    private Text drAutoLabel;
    private RectTransform drAutoRt;
    private Image drAutoImg;
    private readonly RectTransform[] drChipRts = new RectTransform[8];
    private readonly Image[] drChipImgs = new Image[8];
    private readonly Outline[] drChipEdges = new Outline[8];
    private readonly Text[] drChipL1 = new Text[8], drChipL2 = new Text[8];
    private readonly RectTransform[] drOptRts = new RectTransform[3];
    private readonly Image[] drOptImgs = new Image[3];
    private readonly Outline[] drOptEdges = new Outline[3];
    private readonly Text[] drOptTexts = new Text[3];

    private class DrRow
    {
        public GameObject root;
        public Image bg, swatch;
        public Text l1, l1r, l2, l3;
    }
    private readonly DrRow[] drRows = new DrRow[3];

    // dynamic bubble / speaker / marker of the current beat
    private RectTransform drBubbleRt;
    private Text drBubbleBody;
    private string drBubbleStr = "";
    private Vector2 drBubbleHome;
    private RectTransform drSpeakerRt;
    private Vector2 drSpeakerHome;
    private float drSpeakerBox;
    private RectTransform drDiamondRt;
    private Vector2 drDiamondHome;

    // ---- director data prep --------------------------------------------------------------

    private class DrOption
    {
        public string key, label, hint;
        public List<LogMessage> msgs;
    }

    private class DrBeat
    {
        public string num, act, title, kind;   // kind: "msg" | "choice" | "spread" | "aftermath"
        public List<LogMessage> msgs;
        public int pick;
        public int roundIdx;
        public int venue;
        public bool present;
    }

    private class DirectorPrep
    {
        public LogData logObj;
        public int rounds;
        public readonly List<DrBeat> beats = new List<DrBeat>();
        public readonly List<DrOption> options = new List<DrOption>();
    }
    private DirectorPrep drPrep;
    private string drCurKind = "";
    private LogMessage drCurLead;

    // speaker slots per venue (reference px 1920x1080): [0] is always the speaker
    private static readonly float[][] DrSlotPx =
    {
        new[] { 400f, 260f, 1560f, 1700f },   // 会议室：绕开圆桌
        new[] { 500f, 320f, 680f, 860f },     // 办公室
        new[] { 500f, 320f, 680f, 860f },     // 街道
        new[] { 800f, 660f, 960f, 1120f },    // 住宅：电视前
    };
    private static readonly float[] DrFloorPy = { 900f, 860f, 765f, 805f };
    private static readonly float[] DrActorScale = { 1.35f, 1.35f, 1.42f, 1.6f };

    private static string DrVenueName(int v)
    {
        return v >= 0 && v < StVenueNames.Length ? StVenueNames[v] : "全场景";
    }

    private static string DrBody(LogMessage m)
    {
        if (m == null) return "";
        return string.IsNullOrEmpty(m.text) ? (m.template_text ?? "") : m.text;
    }

    private static bool DrTwoBehavior(StagePrep p)
    {
        return p != null && p.offTotal > 0 && !string.IsNullOrEmpty(p.offKey) && !string.IsNullOrEmpty(p.onKey) && p.offKey != p.onKey;
    }

    private static int DrOffCount(StagePrep p, DemoRound rd)
    {
        if (p == null || rd == null || rd.agents == null || string.IsNullOrEmpty(p.offKey)) return 0;
        int n = 0;
        foreach (var a in rd.agents) if (a != null && a.behavior == p.offKey) n++;
        return n;
    }

    private static string DrOutletKindOf(StagePrep p, LogMessage m)
    {
        string k;
        if (p != null && m != null && m.sender != null && p.outletKind.TryGetValue(m.sender, out k)) return k;
        return "media";
    }

    private string DrBehaviorAt(string sender, int round)
    {
        if (string.IsNullOrEmpty(sender) || stPrep == null || !stPrep.agentVenue.ContainsKey(sender)) return "";
        var rd = ScenarioRound(Mathf.Clamp(round - 1, 0, Mathf.Max(0, RoundsCount() - 1)));
        var st = AgentAt(rd, sender);
        if (st != null && !string.IsNullOrEmpty(st.behavior) && st.behavior != "stay") return st.behavior;
        var first = ScenarioRound(0);
        st = AgentAt(first, sender);
        return st != null ? (st.behavior ?? "") : "";
    }

    // byRound: earliest round first (ties → higher influence); else highest influence first (ties → earlier round)
    private static List<LogMessage> DrFilter(List<LogMessage> all, Func<LogMessage, bool> pred, bool byRound)
    {
        var r = new List<LogMessage>();
        foreach (var m in all) if (m != null && pred(m)) r.Add(m);
        r.Sort((a, b) =>
        {
            int c = byRound ? a.round.CompareTo(b.round) : b.influence.CompareTo(a.influence);
            if (c != 0) return c;
            c = byRound ? b.influence.CompareTo(a.influence) : a.round.CompareTo(b.round);
            if (c != 0) return c;
            return string.CompareOrdinal(a.message_id ?? "", b.message_id ?? "");
        });
        return r;
    }

    private void DrSetMsgs(DrBeat b, List<LogMessage> list)
    {
        if (list == null || list.Count == 0) { b.present = false; b.msgs = null; return; }
        if (list.Count > 12) list.RemoveRange(12, list.Count - 12);
        b.msgs = list;
        b.pick = 0;
        b.present = true;
        b.roundIdx = Mathf.Clamp(list[0].round - 1, 0, Mathf.Max(0, RoundsCount() - 1));
        b.venue = StageVenueOfMessage(stPrep, list[0]);
    }

    private void DirectorEnsurePrep()
    {
        StageEnsurePrep();
        if (drPrep != null && drPrep.logObj == log) return;
        var p = new DirectorPrep();
        p.logObj = log;
        p.rounds = Mathf.Max(1, RoundsCount());
        var all = new List<LogMessage>();
        if (log != null && log.messages != null)
            foreach (var m in log.messages) if (m != null) all.Add(m);
        var sp = stPrep;
        int R = p.rounds;
        int t50 = log != null && log.meta != null ? log.meta.t50 : 0;

        // 01 引子：第一条出口消息（媒体报道 / 公司公告 / 独立复核），没有出口就退到第一条消息
        var b1 = new DrBeat { num = "01", act = "引子", kind = "msg", title = "第一条消息" };
        var outs = DrFilter(all, m => IsOutletMsg(m), true);
        if (outs.Count > 0)
        {
            string ok = DrOutletKindOf(sp, outs[0]);
            b1.title = ok == "company" ? "公司发布公告"
                : (ok == "independent" ? "独立复核公布" : StOutletLabel(sp, "media") + "首发报道");
            DrSetMsgs(b1, outs);
        }
        else
        {
            var first = DrFilter(all, m => true, true);
            if (first.Count > 0)
            {
                b1.title = first[0].kind == "rumor" ? "首条私下转述"
                    : (first[0].kind == "question" ? "首条私下追问" : "第一条消息");
                DrSetMsgs(b1, first);
            }
        }
        p.beats.Add(b1);

        // 02 发酵：私下转述里传播最广的一条
        var b2 = new DrBeat { num = "02", act = "发酵", kind = "msg", title = "私下转述扩散" };
        var rum = DrFilter(all, m => !IsOutletMsg(m) && m.kind == "rumor" && m.channel == "private", false);
        if (rum.Count == 0) rum = DrFilter(all, m => !IsOutletMsg(m) && m.kind == "rumor", false);
        if (rum.Count == 0) rum = DrFilter(all, m => !IsOutletMsg(m) && m.kind == "question", false);
        if (rum.Count == 0) rum = DrFilter(all, m => !IsOutletMsg(m) && m.kind != "action", false);
        if (rum.Count > 0)
        {
            b2.title = rum[0].kind == "rumor" ? (rum[0].channel == "private" ? "私下转述扩散" : "私下转发扩散")
                : (rum[0].kind == "question" ? "私下追问" : "个体发声");
            DrSetMsgs(b2, rum);
        }
        p.beats.Add(b2);

        // 03 用户选择：听到传闻后，普通用户可以怎么选（关掉功能 / 继续用 / 转告他人）
        var b3 = new DrBeat { num = "03", act = "用户选择", kind = "choice", title = "关掉，还是继续用？" };
        var opts = new List<DrOption>();
        if (DrTwoBehavior(sp))
        {
            var offMsgs = DrFilter(all, m => !IsOutletMsg(m) && m.kind == "action", false);
            if (offMsgs.Count == 0)
                offMsgs = DrFilter(all, m => !IsOutletMsg(m) && DrBehaviorAt(m.sender, m.round) == sp.offKey, false);
            if (offMsgs.Count > 0)
                opts.Add(new DrOption
                {
                    key = "off",
                    label = BehaviorLabel(sp.offKey),
                    hint = "有人选择「" + BehaviorLabel(sp.offKey) + "」",
                    msgs = offMsgs,
                });

            var onMsgs = DrFilter(all, m => !IsOutletMsg(m) && m.kind != "action" && DrBehaviorAt(m.sender, m.round) == sp.onKey, false);
            if (onMsgs.Count > 0)
                opts.Add(new DrOption
                {
                    key = "on",
                    label = BehaviorLabel(sp.onKey),
                    hint = "也有人选择「" + BehaviorLabel(sp.onKey) + "」照常使用",
                    msgs = onMsgs,
                });
        }
        var relay = DrFilter(all, m => !IsOutletMsg(m) && m.kind == "rumor" && m.channel == "private", false);
        if (relay.Count == 0) relay = DrFilter(all, m => !IsOutletMsg(m) && m.kind == "rumor", false);
        if (relay.Count > 0)
            opts.Add(new DrOption
            {
                key = "relay",
                label = "转告他人",
                hint = "把听到的悄悄转告别人",
                msgs = relay,
            });
        p.options.AddRange(opts);
        if (opts.Count > 0)
        {
            b3.present = true;
            b3.msgs = opts[0].msgs;
            b3.pick = 0;
        }
        p.beats.Add(b3);

        // 04 应对 · 追问：记者追问 / 公开求证
        var b4 = new DrBeat { num = "04", act = "应对 · 追问", kind = "msg", title = "记者追问" };
        var qs = DrFilter(all, m => !IsOutletMsg(m) && m.kind == "question", true);
        if (qs.Count == 0) qs = DrFilter(all, m => !IsOutletMsg(m) && m.sdqc == "Query", true);
        if (qs.Count > 0)
        {
            b4.title = qs[0].sender_role == "journalist" || GroupOf(qs[0].sender) == "B" ? "记者追问" : "公开求证";
            DrSetMsgs(b4, qs);
        }
        p.beats.Add(b4);

        // 05 应对 · 回应：公司公告 / 辟谣
        var b5 = new DrBeat { num = "05", act = "应对 · 回应", kind = "msg", title = "公司回应" };
        var co = DrFilter(all, m => IsOutletMsg(m) && DrOutletKindOf(sp, m) == "company", true);
        if (co.Count == 0) co = DrFilter(all, m => IsOutletMsg(m) && (m.kind == "debunk" || m.kind == "announcement" || m.kind == "prebunk"), true);
        if (co.Count == 0) co = DrFilter(all, m => !IsOutletMsg(m) && m.sender_role == "company" && (m.kind == "debunk" || m.kind == "announcement" || m.kind == "prebunk"), true);
        if (co.Count == 0) co = DrFilter(all, m => !IsOutletMsg(m) && (m.sender_role == "company" || GroupOf(m.sender) == "C"), true);
        if (co.Count > 0)
        {
            DrSetMsgs(b5, co);
            bool o5 = IsOutletMsg(co[0]);
            string k5 = co[0].kind ?? "";
            if (o5) b5.title = k5 == "debunk" ? "公司声明" : (k5 == "announcement" || k5 == "prebunk" ? "公司公告" : "公司回应");
            else if (k5 == "debunk" || k5 == "announcement" || k5 == "prebunk") b5.title = "公司回应";
            else if (k5 == "comment" || k5 == "speech") b5.title = "公司公开表态";
            else b5.title = "公司内部议论";
        }
        p.beats.Add(b5);

        // 06 应对 · 核查：独立实验室复核 / 分析师求证
        var b6 = new DrBeat { num = "06", act = "应对 · 核查", kind = "msg", title = "独立核查" };
        var ind = DrFilter(all, m => IsOutletMsg(m) && DrOutletKindOf(sp, m) == "independent", true);
        if (ind.Count == 0) ind = DrFilter(all, m => !IsOutletMsg(m) && (m.sender_role == "analyst" || m.sender_role == "scientist" || m.sender_role == "expert")
            && (m.kind == "question" || m.kind == "comment" || m.kind == "debunk" || m.kind == "announcement"), true);
        if (ind.Count == 0) ind = DrFilter(all, m => !IsOutletMsg(m) && (m.sender_role == "analyst" || m.sender_role == "scientist" || m.sender_role == "expert" || GroupOf(m.sender) == "E"), true);
        if (ind.Count > 0)
        {
            string k6 = ind[0].kind ?? "";
            if (IsOutletMsg(ind[0])) b6.title = StOutletLabel(sp, "independent") + "复核";
            else if (k6 == "question") b6.title = "分析师追问";
            else if (k6 == "debunk" || k6 == "announcement" || k6 == "prebunk") b6.title = "分析师释疑";
            else if (k6 == "rumor") b6.title = "分析师私下议论";
            else b6.title = "分析师表态";
            DrSetMsgs(b6, ind);
        }
        p.beats.Add(b6);

        // 07 扩散：全体信念首次跨过 0.6 的那一轮（没跨过就看峰值轮）
        var b7 = new DrBeat { num = "07", act = "扩散", kind = "spread", title = "全体跨过 0.6 门槛" };
        int peak = 0;
        float best = -1f;
        for (int i = 0; i < R; i++)
        {
            float ov = OverallMean(ScenarioRound(i));
            if (ov > best) { best = ov; peak = i; }
        }
        if (t50 > 0) { b7.roundIdx = Mathf.Clamp(t50 - 1, 0, R - 1); b7.title = "全体跨过 0.6 门槛"; }
        else { b7.roundIdx = peak; b7.title = "峰值在第 " + (peak + 1) + " 轮"; }
        b7.present = true;
        b7.venue = StOffice;
        p.beats.Add(b7);

        // 08 余波：末轮终局
        var b8 = new DrBeat { num = "08", act = "余波", kind = "aftermath", title = "终局 · 第 " + R + " 轮" };
        b8.roundIdx = R - 1;
        b8.present = true;
        b8.venue = StOffice;
        p.beats.Add(b8);

        drPrep = p;
        drCurKind = "";
        drCurLead = null;
    }

    // ---- static build --------------------------------------------------------------------

    private void BuildDirectorRoot()
    {
        var go = new GameObject("DirectorRoot");
        go.transform.SetParent(canvas.transform, false);
        var rt = go.AddComponent<RectTransform>();
        rt.anchorMin = Vector2.zero; rt.anchorMax = Vector2.one; rt.offsetMin = Vector2.zero; rt.offsetMax = Vector2.zero;
        dirRoot = go;

        PanelAtTL(dirRoot.transform, "DirFrame", new Color(0.20f, 0.15f, 0.11f, 1f), StX - 4f, StY - 4f, StW + 8f, StH + 8f);
        var vpGo = PanelAtTL(dirRoot.transform, "DirStage", new Color(0.14f, 0.11f, 0.09f, 1f), StX, StY, StW, StH);
        vpGo.AddComponent<RectMask2D>();
        var vp = (RectTransform)vpGo.transform;

        var bgGo = new GameObject("Bg");
        bgGo.transform.SetParent(vp, false);
        drBg = bgGo.AddComponent<Image>();
        drBg.sprite = StSprite(StVenueBg[StStreet]);
        drBg.color = Color.white;
        drBg.raycastTarget = false;
        var bgRt = (RectTransform)bgGo.transform;
        bgRt.anchorMin = Vector2.zero; bgRt.anchorMax = Vector2.one; bgRt.offsetMin = Vector2.zero; bgRt.offsetMax = Vector2.zero;

        drActors = StLayer(vp, "Actors");
        drOverlay = StLayer(vp, "Overlay");

        // golden act plate (top-left, like the storyboard's stage text)
        drPhasePlate = PanelAtTL(vp, "PhasePlate", new Color(0.20f, 0.13f, 0.07f, 0.86f), 14f, 14f, 260f, 58f);
        var pe = drPhasePlate.AddComponent<Outline>();
        pe.effectColor = new Color(0.85f, 0.62f, 0.18f, 0.95f);
        pe.effectDistance = new Vector2(2.5f, -2.5f);
        pe.useGraphicAlpha = true;
        drPhasePlateRt = (RectTransform)drPhasePlate.transform;
        drPhaseText = TextAtTL(drPhasePlate.transform, "T", "", 34, GoldLight, TextAnchor.MiddleCenter, 0f, 4f, 260f, 50f);
        drPhaseText.horizontalOverflow = HorizontalWrapMode.Overflow;
        drPhaseTextRt = drPhaseText.rectTransform;

        drPhaseSub = TextAtTL(vp, "PhaseSub", "", 16, new Color(1f, 0.95f, 0.82f, 1f), TextAnchor.MiddleLeft, 18f, 76f, 900f, 24f, true);
        drPhaseSub.horizontalOverflow = HorizontalWrapMode.Overflow;
        var pse = drPhaseSub.gameObject.AddComponent<Outline>();
        pse.effectColor = new Color(0.15f, 0.10f, 0.06f, 0.95f);
        pse.effectDistance = new Vector2(1.4f, -1.4f);
        pse.useGraphicAlpha = true;

        var capGo = PanelAtTL(vp, "Caption", new Color(0.12f, 0.09f, 0.07f, 0.80f), 12f, StH - 38f, 300f, 26f);
        drCaptionBgRt = (RectTransform)capGo.transform;
        drCaptionText = TextAtTL(capGo.transform, "T", "", 13, GoldLight, TextAnchor.MiddleLeft, 10f, 3f, 280f, 20f);
        drCaptionText.horizontalOverflow = HorizontalWrapMode.Overflow;

        // outlet card (headline / announcement / audit result)
        var oc = PanelAtTL(dirRoot.transform, "OutletCard", Parchment, StX + 330f, StY + 150f, DrOutletW, 320f);
        var oce = oc.AddComponent<Outline>();
        oce.effectColor = Brown; oce.effectDistance = new Vector2(3f, -3f); oce.useGraphicAlpha = true;
        drOutletCard = oc;
        var ob = PanelAtTL(oc.transform, "Band", new Color(0.30f, 0.46f, 0.72f, 1f), 14f, 14f, DrOutletW - 28f, 44f);
        drOutletBand = ob.GetComponent<Image>();
        drOutletBandText = TextAtTL(ob.transform, "T", "", 20, Color.white, TextAnchor.MiddleLeft, 12f, 6f, DrOutletW - 52f, 32f);
        drOutletBandText.horizontalOverflow = HorizontalWrapMode.Overflow;
        drOutletBody = TextAtTL(oc.transform, "Body", "", 30, BubbleInk, TextAnchor.MiddleCenter, 24f, 70f, DrOutletW - 56f, 156f);
        drOutletBody.lineSpacing = 0.95f;
        drOutletSub = TextAtTL(oc.transform, "Sub", "", 16, MutedInk, TextAnchor.MiddleCenter, 24f, 234f, DrOutletW - 56f, 64f);
        drOutletSub.lineSpacing = 0.95f;
        oc.SetActive(false);

        // behaviour chip (bottom-right of the viewport)
        var cc = PanelAtTL(dirRoot.transform, "ChoiceChip", new Color(0.14f, 0.38f, 0.25f, 0.95f), StX + DrW - 400f, StY + DrH - 52f, 372f, 34f);
        var cce = cc.AddComponent<Outline>();
        cce.effectColor = new Color(0.08f, 0.22f, 0.14f, 1f); cce.effectDistance = new Vector2(2f, -2f); cce.useGraphicAlpha = true;
        drChoiceChip = cc;
        drChoiceText = TextAtTL(cc.transform, "T", "", 15, Color.white, TextAnchor.MiddleCenter, 0f, 4f, 372f, 26f);
        drChoiceText.horizontalOverflow = HorizontalWrapMode.Overflow;
        cc.SetActive(false);

        // five-group report card
        float rw = DrW - 60f, rh = DrH - 60f;
        var rc = PanelAtTL(dirRoot.transform, "ReportCard", Parchment, StX + 30f, StY + 30f, rw, rh);
        var rce = rc.AddComponent<Outline>();
        rce.effectColor = Brown; rce.effectDistance = new Vector2(3f, -3f); rce.useGraphicAlpha = true;
        drReportCard = rc;
        drCardTitle = TextAtTL(rc.transform, "Title", "", 30, Ink, TextAnchor.MiddleLeft, 34f, 16f, 540f, 40f);
        drCardSub = TextAtTL(rc.transform, "Sub", "", 16, MutedInk, TextAnchor.MiddleRight, rw - 540f, 26f, 506f, 24f);
        for (int i = 0; i < 5; i++)
        {
            float y = 86f + i * 66f;
            drCardLabels[i] = TextAtTL(rc.transform, "L" + i, "", 20, Ink, TextAnchor.MiddleLeft, 34f, y, 200f, 30f);
            PanelAtTL(rc.transform, "Track" + i, new Color(0.85f, 0.82f, 0.74f, 1f), 236f, y + 9f, DrBarW, 14f);
            var fill = PanelAtTL(rc.transform, "Fill" + i, Color.white, 236f, y + 9f, 0f, 14f);
            drCardFills[i] = fill.GetComponent<Image>();
            drCardVals[i] = TextAtTL(rc.transform, "V" + i, "", 21, Ink, TextAnchor.MiddleRight, 770f, y - 2f, 130f, 32f);
            drCardOps[i] = TextAtTL(rc.transform, "O" + i, "", 15, RoleInk, TextAnchor.MiddleLeft, 912f, y + 2f, 160f, 26f);
        }
        drCardFoot1 = TextAtTL(rc.transform, "F1", "", 22, Ink, TextAnchor.MiddleCenter, 34f, 430f, rw - 68f, 34f);
        drCardFoot2 = TextAtTL(rc.transform, "F2", "", 20, Ink, TextAnchor.MiddleCenter, 34f, 472f, rw - 68f, 32f);
        drCardFoot3 = TextAtTL(rc.transform, "F3", "", 15, MutedInk, TextAnchor.MiddleCenter, 34f, 520f, rw - 68f, 24f);
        rc.SetActive(false);

        // empty-slot card
        var ec = PanelAtTL(dirRoot.transform, "EmptyCard", Parchment, StX + 250f, StY + 210f, DrW - 500f, 200f);
        var ece = ec.AddComponent<Outline>();
        ece.effectColor = Brown; ece.effectDistance = new Vector2(3f, -3f); ece.useGraphicAlpha = true;
        drEmptyCard = ec;
        drEmptyTitle = TextAtTL(ec.transform, "T", "", 28, Ink, TextAnchor.MiddleCenter, 20f, 44f, DrW - 540f, 42f);
        drEmptySubText = TextAtTL(ec.transform, "S", "", 17, MutedInk, TextAnchor.MiddleCenter, 30f, 100f, DrW - 560f, 60f);
        ec.SetActive(false);

        BuildDirectorPanel(dirRoot.transform);
        go.SetActive(false);
    }

    private void BuildDirectorPanel(Transform root)
    {
        var pan = PanelAtTL(root, "DirectorPanel", Parchment, StPanelX, StY, StPanelW, StPanelH);
        var pe = pan.AddComponent<Outline>();
        pe.effectColor = Brown; pe.effectDistance = new Vector2(3f, -3f); pe.useGraphicAlpha = true;
        var t = pan.transform;

        drHead = TextAtTL(t, "Head", "导演台", 20, Ink, TextAnchor.MiddleLeft, 18f, 8f, 350f, 28f);
        drHead.horizontalOverflow = HorizontalWrapMode.Overflow;

        var ac = PanelAtTL(t, "AutoChip", CellNormal, 384f, 8f, 122f, 30f);
        var ace = ac.AddComponent<Outline>();
        ace.effectColor = Brown; ace.effectDistance = new Vector2(1.5f, -1.5f); ace.useGraphicAlpha = true;
        drAutoRt = (RectTransform)ac.transform;
        drAutoImg = ac.GetComponent<Image>();
        drAutoLabel = TextAtTL(ac.transform, "L", "自动播放：关", 13, Ink, TextAnchor.MiddleCenter, 0f, 2f, 122f, 26f);
        drAutoLabel.horizontalOverflow = HorizontalWrapMode.Overflow;

        for (int i = 0; i < 8; i++)
        {
            float x = (i % 2 == 0) ? 14f : 264f;
            float y = 46f + (i / 2) * 74f;
            var chip = PanelAtTL(t, "BeatChip" + i, CellNormal, x, y, 242f, 66f);
            var ce = chip.AddComponent<Outline>();
            ce.effectColor = Brown; ce.effectDistance = new Vector2(2f, -2f); ce.useGraphicAlpha = true;
            drChipRts[i] = (RectTransform)chip.transform;
            drChipImgs[i] = chip.GetComponent<Image>();
            drChipEdges[i] = ce;
            drChipL1[i] = TextAtTL(chip.transform, "L1", "", 16, Ink, TextAnchor.MiddleLeft, 10f, 8f, 222f, 24f);
            drChipL1[i].horizontalOverflow = HorizontalWrapMode.Overflow;
            drChipL2[i] = TextAtTL(chip.transform, "L2", "", 12, RoleInk, TextAnchor.MiddleLeft, 10f, 36f, 222f, 20f);
            drChipL2[i].horizontalOverflow = HorizontalWrapMode.Overflow;
        }

        PanelAtTL(t, "Divider", new Color(0.86f, 0.80f, 0.68f, 1f), 18f, 344f, 484f, 2f);
        drDesc = TextAtTL(t, "Desc", "", 14, Ink, TextAnchor.UpperLeft, 18f, 350f, 484f, 72f);
        drDesc.lineSpacing = 0.95f;

        drOptHead = TextAtTL(t, "OptHead", "用户可以选择 · 按 W/S 换一种反应", 14, Ink, TextAnchor.MiddleLeft, 18f, 428f, 484f, 22f);
        drOptHead.horizontalOverflow = HorizontalWrapMode.Overflow;
        drOptHead.gameObject.SetActive(false);
        for (int i = 0; i < 3; i++)
        {
            float x = 14f + i * 165f;
            var chip = PanelAtTL(t, "OptChip" + i, CellNormal, x, 452f, 154f, 34f);
            var ce = chip.AddComponent<Outline>();
            ce.effectColor = Brown; ce.effectDistance = new Vector2(1.5f, -1.5f); ce.useGraphicAlpha = true;
            drOptRts[i] = (RectTransform)chip.transform;
            drOptImgs[i] = chip.GetComponent<Image>();
            drOptEdges[i] = ce;
            drOptTexts[i] = TextAtTL(chip.transform, "T", "", 13, Ink, TextAnchor.MiddleCenter, 0f, 3f, 154f, 26f);
            drOptTexts[i].horizontalOverflow = HorizontalWrapMode.Overflow;
            chip.SetActive(false);
        }

        drRowHead = TextAtTL(t, "RowHead", "", 14, Ink, TextAnchor.MiddleLeft, 18f, 492f, 484f, 22f);
        drRowHead.horizontalOverflow = HorizontalWrapMode.Overflow;
        for (int i = 0; i < 3; i++)
        {
            var row = new DrRow();
            row.root = PanelAtTL(t, "Row" + i, RowPaper, 14f, 518f + i * 62f, 492f, 58f);
            var rt = row.root.transform;
            row.bg = row.root.GetComponent<Image>();
            row.swatch = PanelAtTL(rt, "Sw", Color.white, 0f, 0f, 5f, 58f).GetComponent<Image>();
            row.l1 = TextAtTL(rt, "L1", "", 13, Ink, TextAnchor.MiddleLeft, 12f, 3f, 280f, 18f);
            row.l1r = TextAtTL(rt, "L1R", "", 11, MutedInk, TextAnchor.MiddleRight, 280f, 4f, 204f, 16f);
            row.l2 = TextAtTL(rt, "L2", "", 12, RowInk, TextAnchor.MiddleLeft, 12f, 20f, 468f, 17f);
            row.l3 = TextAtTL(rt, "L3", "", 11, MutedInk, TextAnchor.MiddleLeft, 12f, 38f, 468f, 16f);
            row.l1.horizontalOverflow = HorizontalWrapMode.Overflow;
            row.l1r.horizontalOverflow = HorizontalWrapMode.Overflow;
            row.l2.horizontalOverflow = HorizontalWrapMode.Overflow;
            row.l3.horizontalOverflow = HorizontalWrapMode.Overflow;
            drRows[i] = row;
        }

        drHint = TextAtTL(t, "Hint", "空格 自动 · ←/→ 换幕 · W/S 换选项 · R 回第一幕 · 点芯片或行跳转", 12, MutedInk, TextAnchor.MiddleLeft, 18f, 706f, 484f, 18f);
        drHint.horizontalOverflow = HorizontalWrapMode.Overflow;
    }

    // ---- mode plumbing -------------------------------------------------------------------

    private void DirectorOnScenarioActivated()
    {
        drPrep = null;
        drBeat = 0;
        drPlaying = false;
        drPlayTimer = 0f;
        drOption = 0;
        drOptMsgIdx = 0;
        drAnimT = 0f;
        drCurKind = "";
        drCurLead = null;
        if (dirRoot != null && dirRoot.activeSelf) DirectorRefresh();
    }

    private void OnEnterDirectorMode()
    {
        if (dirRoot == null) return;
        drPlaying = false;
        drPlayTimer = 0f;
        drBeat = 0;
        DirectorRefresh();
    }

    private void DirectorReset()
    {
        drPlaying = false;
        drPlayTimer = 0f;
        drBeat = 0;
        drOption = 0;
        drOptMsgIdx = 0;
        DirectorRefresh();
    }

    private void DirectorSetBeat(int i)
    {
        if (drPrep == null) { drDirty = true; return; }
        int n = Mathf.Max(1, drPrep.beats.Count);
        drBeat = Mathf.Clamp(i, 0, n - 1);
        drPlayTimer = 0f;
        DirectorRefresh();
    }

    private void DirectorSelectOption(int i)
    {
        if (drPrep == null || drPrep.options.Count == 0) return;
        drOption = ((i % drPrep.options.Count) + drPrep.options.Count) % drPrep.options.Count;
        drOptMsgIdx = 0;
        drPlayTimer = 0f;
        DirectorRefresh();
    }

    private void DirectorCycleOption(int d)
    {
        if (drCurKind != "choice" || drPrep == null || drPrep.options.Count == 0) return;
        DirectorSelectOption(drOption + d);
    }

    private void DirectorPickRow(int i)
    {
        if (drPrep == null) return;
        if (drBeat < 0 || drBeat >= drPrep.beats.Count) return;
        var b = drPrep.beats[drBeat];
        if (b.msgs == null || i < 0 || i >= b.msgs.Count) return;
        if (drCurKind == "choice") drOptMsgIdx = i;
        b.pick = i;
        drPlayTimer = 0f;
        DirectorRefresh();
    }

    private bool HandleDirectorClick(Vector2 sp)
    {
        if (drAutoRt != null && RectTransformUtility.RectangleContainsScreenPoint(drAutoRt, sp, null))
        {
            drPlaying = !drPlaying;
            drPlayTimer = 0f;
            DirectorRefresh();
            return true;
        }
        for (int i = 0; i < drChipRts.Length; i++)
            if (drChipRts[i] != null && drChipRts[i].gameObject.activeSelf && RectTransformUtility.RectangleContainsScreenPoint(drChipRts[i], sp, null))
            {
                drPlaying = false;
                DirectorSetBeat(i);
                return true;
            }
        if (drCurKind == "choice")
        {
            for (int i = 0; i < drOptRts.Length; i++)
                if (drOptRts[i] != null && drOptRts[i].gameObject.activeSelf && RectTransformUtility.RectangleContainsScreenPoint(drOptRts[i], sp, null))
                {
                    drPlaying = false;
                    DirectorSelectOption(i);
                    return true;
                }
        }
        for (int i = 0; i < drRows.Length; i++)
        {
            var row = drRows[i];
            if (row != null && row.root.activeSelf && RectTransformUtility.RectangleContainsScreenPoint((RectTransform)row.root.transform, sp, null))
            {
                drPlaying = false;
                DirectorPickRow(i);
                return true;
            }
        }
        return false;
    }

    private void PumpDirector()
    {
        if (dirRoot == null) return;
        DirectorEnsurePrep();
        if (!captureMode)
        {
            drAnimT += Time.deltaTime;
            if (drPlaying)
            {
                drPlayTimer += Time.deltaTime;
                if (drPlayTimer >= DrBeatSeconds)
                {
                    drPlayTimer = 0f;
                    if (drPrep != null && drBeat < drPrep.beats.Count - 1) { drBeat++; DirectorRefresh(); }
                    else { drPlaying = false; RefreshDirectorBadge(); }
                }
            }
        }
        if (drDirty) DirectorRefresh();
        DirectorDrive();
    }

    // ---- per-beat refresh ----------------------------------------------------------------

    private void DirectorRefresh()
    {
        if (dirRoot == null || log == null) return;
        DirectorEnsurePrep();
        var p = drPrep;
        int n = p.beats.Count;
        if (n == 0) return;
        drBeat = Mathf.Clamp(drBeat, 0, n - 1);
        drAnimT = 0f;
        drDirty = false;
        var b = p.beats[drBeat];

        if (b.kind == "choice")
        {
            if (p.options.Count == 0) { b.present = false; b.msgs = null; }
            else
            {
                drOption = ((drOption % p.options.Count) + p.options.Count) % p.options.Count;
                var op = p.options[drOption];
                b.msgs = op.msgs;
                b.present = true;
                b.pick = Mathf.Clamp(drOptMsgIdx, 0, Mathf.Max(0, op.msgs.Count - 1));
                drOptMsgIdx = b.pick;
            }
        }

        LogMessage lead = null;
        if (b.present && b.msgs != null && b.msgs.Count > 0 && b.kind != "spread" && b.kind != "aftermath")
        {
            b.pick = Mathf.Clamp(b.pick, 0, b.msgs.Count - 1);
            lead = b.msgs[b.pick];
        }
        int R = Mathf.Max(1, p.rounds);
        int rIdx = lead != null ? Mathf.Clamp(lead.round - 1, 0, R - 1) : Mathf.Clamp(b.roundIdx, 0, R - 1);
        bool outlet = lead != null && IsOutletMsg(lead);
        int venue = Mathf.Clamp(lead != null ? StageVenueOfMessage(stPrep, lead) : b.venue, 0, 3);

        string kind;
        if (!b.present) kind = "absent";
        else if (b.kind == "spread" || b.kind == "aftermath") kind = b.kind;
        else if (b.kind == "choice") kind = "choice";
        else kind = outlet ? "outlet" : "speech";
        drCurKind = kind;
        drCurLead = lead;

        bool card = kind == "spread" || kind == "aftermath";
        bool showBubble = kind == "speech" || kind == "choice";
        bool showOutlet = kind == "outlet";
        bool showChoice = kind == "choice";
        bool showEmpty = kind == "absent";

        // golden act plate + subtitle
        string actLine = b.num + "  " + b.act;
        float pw = Mathf.Max(190f, TextWidth(actLine, 34f) + 46f);
        drPhasePlateRt.sizeDelta = new Vector2(pw, 58f);
        drPhaseTextRt.sizeDelta = new Vector2(pw, 50f);
        drPhaseText.text = actLine;
        drPhaseSub.text = b.title + (showEmpty ? "" : "  ·  第 " + (rIdx + 1) + " 轮" + (card ? "" : " · " + DrVenueName(venue)));

        // background
        var bgSp = StSprite(StVenueBg[venue]);
        if (bgSp != null && drBg.sprite != bgSp) drBg.sprite = bgSp;
        drBg.color = card ? new Color(0.34f, 0.31f, 0.27f, 1f) : (showEmpty ? new Color(0.46f, 0.43f, 0.39f, 1f) : Color.white);

        // caption chip
        string cap = showEmpty ? "本场景没有这一环节" : "第 " + (rIdx + 1) + " / " + R + " 轮 · " + (card ? "全体" : DrVenueName(venue));
        float capW = TextWidth(cap, 13f) + 26f;
        drCaptionBgRt.sizeDelta = new Vector2(capW, 26f);
        drCaptionText.text = cap;
        drCaptionText.rectTransform.sizeDelta = new Vector2(capW - 8f, 20f);

        // dynamic layers
        StClear(drActors);
        StClear(drOverlay);
        drBubbleRt = null; drBubbleBody = null; drBubbleStr = ""; drBubbleHome = Vector2.zero;
        drSpeakerRt = null; drSpeakerHome = Vector2.zero; drSpeakerBox = 0f;
        drDiamondRt = null; drDiamondHome = Vector2.zero;

        if (drOutletCard.activeSelf != showOutlet) drOutletCard.SetActive(showOutlet);
        if (drChoiceChip.activeSelf != showChoice) drChoiceChip.SetActive(showChoice);
        if (drReportCard.activeSelf != card) drReportCard.SetActive(card);
        if (drEmptyCard.activeSelf != showEmpty) drEmptyCard.SetActive(showEmpty);
        bool chromeOn = !card;
        if (drPhasePlate != null && drPhasePlate.activeSelf != chromeOn) drPhasePlate.SetActive(chromeOn);
        if (drPhaseSub != null && drPhaseSub.gameObject.activeSelf != chromeOn) drPhaseSub.gameObject.SetActive(chromeOn);
        if (drCaptionBgRt != null && drCaptionBgRt.gameObject.activeSelf != chromeOn) drCaptionBgRt.gameObject.SetActive(chromeOn);

        if (showOutlet)
        {
            string ok = DrOutletKindOf(stPrep, lead);
            string g = ok == "company" ? "C" : (ok == "independent" ? "E" : "B");
            Vector2 pos = StP(210f, DrFloorPy[venue]);
            float box = 128f * 1.45f * StK;
            ImageNode(drActors, "A_outlet", StSprite("agent_" + g + "_front"), Color.white, new Vector2(0.5f, 0.5f), pos, new Vector2(box, box));

            string bandTitle = StSenderName(stPrep, lead) + " · "
                + (ok == "company" ? "公告栏" : (ok == "independent" ? "复核公告" : "快讯")) + " · 第 " + lead.round + " 轮";
            drOutletBand.color = StageSwatch(stPrep, lead);
            drOutletBandText.text = bandTitle;
            string body = DrBody(lead);
            drOutletBody.fontSize = LineCount(body, 30f, DrOutletW - 56f) <= 3 ? 30 : 24;
            drOutletBody.text = body;
            string sub = "送达 " + lead.recipients + " 人";
            if (lead.recipients > 1 && !string.IsNullOrEmpty(lead.top_recipient))
                sub += "  ·  最大变化 " + Signed3(lead.max_delta) + " → " + AgentName(lead.top_recipient)
                    + "（信念 " + F2(lead.top_belief_before) + " → " + F2(lead.top_belief_after) + "）";
            drOutletSub.text = sub;
        }
        else if (showBubble && lead != null)
        {
            string speaker = lead.sender;
            var ids = StagePickActors(stPrep, rIdx, venue, 4, speaker);
            var px = DrSlotPx[venue];
            float py = DrFloorPy[venue];
            float sc = DrActorScale[venue];
            for (int i = 0; i < ids.Count && i < px.Length; i++)
            {
                string id = ids[i];
                string g = stPrep.agentGroup.ContainsKey(id) ? stPrep.agentGroup[id] : GroupOf(id);
                Vector2 pos = StP(px[i], py);
                float box = 128f * sc * StK;
                var img = ImageNode(drActors, "A_" + id, StSprite("agent_" + StSpriteGroup(g) + "_front"), Color.white,
                    new Vector2(0.5f, 0.5f), pos, new Vector2(box, box));
                if (i == 0)
                {
                    drSpeakerRt = img.rectTransform;
                    drSpeakerHome = pos;
                    drSpeakerBox = box;
                }
            }
            if (drSpeakerRt != null)
            {
                // yellow diamond marker above the speaker's head
                Vector2 dpos = drSpeakerHome + new Vector2(0f, drSpeakerBox * 0.2656f + 20f);
                var dOuter = Box(drOverlay, dpos, new Vector2(22f, 22f), new Color(0.24f, 0.15f, 0.05f, 1f));
                dOuter.rectTransform.localRotation = Quaternion.Euler(0f, 0f, 45f);
                var dInner = Box(dOuter.transform, Vector2.zero, new Vector2(14f, 14f), new Color(1f, 0.86f, 0.26f, 1f));
                dInner.rectTransform.localRotation = Quaternion.identity;
                dInner.rectTransform.anchoredPosition = Vector2.zero;
                drDiamondRt = dOuter.rectTransform;
                drDiamondHome = dpos;
            }

            string body = DrBody(lead);
            if (body.Length > 0)
            {
                string name = StSenderName(stPrep, lead);
                string role = RoleUnlessInName(name, StRoleLine(stPrep, lead));
                string att = StageAtt(lead.sdqc);
                string tag = StageTag(lead);
                const int fs = 24;
                float headerW = 30f + 46f + 8f + TextWidth(name, 26f) + 6f + TextWidth(role, 16f) + 8f + TextWidth(att, 18f) + 18f + 24f;
                float want = Mathf.Max(headerW + 16f, TextWidth(body, fs) + 30f + 24f + 14f);
                float width = Mathf.Clamp(want, 340f, Mathf.Min(560f, StW - 24f));
                int lines = LineCount(body, fs, width - 54f);
                float lineH = Mathf.Ceil(fs * 1.24f);
                float bh = Mathf.Max(12f + 32f + 4f + lines * lineH + 14f, 122f);
                Vector2 home;
                if (drSpeakerRt != null)
                {
                    float sx = drSpeakerHome.x, sy = drSpeakerHome.y;
                    float hx = sx + drSpeakerBox * 0.5f + 2f + width * 0.5f;
                    float minX = -StW * 0.5f + width * 0.5f + 10f, maxX = StW * 0.5f - width * 0.5f - 10f;
                    if (hx > maxX) hx = sx - drSpeakerBox * 0.5f - 2f - width * 0.5f;
                    hx = Mathf.Clamp(hx, minX, maxX);
                    float topLimit = (hx - width * 0.5f < 330f - StW * 0.5f) ? 108f : 16f;
                    float maxY = StH * 0.5f - bh * 0.5f - topLimit;
                    float minY = -StH * 0.5f + bh * 0.5f + 48f;
                    if (maxY < minY) maxY = minY;
                    float hy = sy + drSpeakerBox * 0.2656f + 38f + bh * 0.5f;
                    hy = Mathf.Clamp(hy, minY, maxY);
                    home = new Vector2(hx, hy);
                }
                else home = new Vector2(0f, 30f);
                var bub = MakeSpeech(drOverlay, tag, name, role, att, body, width, fs, home);
                drBubbleRt = bub.rt;
                drBubbleBody = bub.bodyText;
                drBubbleStr = body;
                drBubbleHome = home;
            }
        }

        if (showChoice)
        {
            if (DrTwoBehavior(stPrep))
            {
                int off = Mathf.Clamp(stPrep.offCount[rIdx], 0, stPrep.offTotal);
                string t = BehaviorLabel(stPrep.offKey) + "  " + off + " / " + stPrep.offTotal + " 人";
                var nl = stPrep.newlyOff[rIdx];
                if (nl != null && nl.Count > 0) t += "  ·  本轮 +" + nl.Count;
                drChoiceText.text = t;
            }
            else drChoiceText.text = "本场景没有可切换行为的角色";
        }

        if (card)
        {
            var rd = ScenarioRound(rIdx);
            bool spread = kind == "spread";
            int t50 = log.meta != null ? log.meta.t50 : 0;
            drCardTitle.text = spread ? "五个群体 · 此刻的信念" : "余波 · 终局";
            drCardSub.text = "第 " + (rIdx + 1) + " 轮 / 共 " + R + " 轮";
            for (int i = 0; i < 5; i++)
            {
                float mean = GroupMean(rd, GroupIds[i]);
                drCardMeans[i] = Mathf.Clamp01(mean);
                drCardLabels[i].text = GroupIds[i] + " " + GroupLabels[i];
                drCardVals[i].text = F2(mean) + " · " + Pct(mean);
                drCardOps[i].text = OpinionLine(mean);
                drCardFills[i].color = mean >= 0.6f ? new Color(0.86f, 0.34f, 0.28f, 1f)
                    : (mean < 0.4f ? new Color(0.28f, 0.52f, 0.84f, 1f) : new Color(0.72f, 0.68f, 0.56f, 1f));
            }
            float ov = OverallMean(rd);
            drCardFoot1.text = "全体平均信念 " + F2(ov) + " · " + OpinionLine(ov);
            if (spread)
            {
                drCardFoot2.text = t50 > 0
                    ? "第 " + t50 + " 轮首次跨过 0.6 门槛：超过一半的人开始相信"
                    : "全程没有跨过 0.6 门槛";
                drCardFoot3.text = "红色 = 已过线（≥ 0.6）  ·  蓝色 = 仍不信（< 0.4）  ·  米色 = 观望";
            }
            else
            {
                string beh = DrTwoBehavior(stPrep)
                    ? DisabledMetricLabel + " " + DrOffCount(stPrep, rd) + " / " + stPrep.offTotal + " 人" : "";
                drCardFoot2.text = (beh.Length > 0 ? beh + "  ·  " : "") + (t50 > 0 ? "第 " + t50 + " 轮跨过 0.6 门槛" : "未跨过 0.6 门槛");
                drCardFoot3.text = "故事到这里结束 · 想看其他桥段，点右边导演台";
            }
        }

        if (showEmpty)
        {
            drEmptyTitle.text = "这个环节在本场景里没有发生";
            drEmptySubText.text = "数据里找不到对应的消息或出口。点右边其他幕继续看，或用上方页签换个场景。";
        }

        DirectorRefreshPanel(b, kind, rIdx, venue, lead);
        RefreshStrip(rIdx);
        RefreshRail(rIdx);
        RefreshDirectorBadge();
    }

    private void DirectorRefreshPanel(DrBeat b, string kind, int rIdx, int venue, LogMessage lead)
    {
        var p = drPrep;
        drHead.text = "导演台 · 第 " + (drBeat + 1) + " / " + p.beats.Count + " 幕";
        drAutoImg.color = drPlaying ? GoldActive : CellNormal;
        drAutoLabel.text = drPlaying ? "自动播放：开" : "自动播放：关";
        drAutoLabel.color = drPlaying ? Color.white : Ink;

        for (int i = 0; i < drChipRts.Length; i++)
        {
            var bb = i < p.beats.Count ? p.beats[i] : null;
            bool on = i == drBeat;
            drChipImgs[i].color = on ? CellSelected : (bb != null && bb.present ? CellNormal : RowPaper);
            drChipEdges[i].effectColor = on ? GoldActive : Brown;
            float ed = on ? 2.5f : 2f;
            drChipEdges[i].effectDistance = new Vector2(ed, -ed);
            if (bb == null) { drChipL1[i].text = ""; drChipL2[i].text = ""; continue; }
            drChipL1[i].text = bb.num + "  " + bb.act;
            drChipL1[i].color = bb.present ? Ink : MutedInk;
            drChipL2[i].text = bb.present ? FitText(bb.title, 12f, 222f) : "本场景无此环节";
            drChipL2[i].color = bb.present ? (on ? Ink : RoleInk) : MutedInk;
        }

        drDesc.text = DirectorDesc(kind, lead, rIdx, venue);

        bool choice = kind == "choice";
        if (drOptHead.gameObject.activeSelf != choice) drOptHead.gameObject.SetActive(choice);
        for (int i = 0; i < drOptRts.Length; i++)
        {
            bool on = choice && i < p.options.Count;
            if (drOptRts[i].gameObject.activeSelf != on) drOptRts[i].gameObject.SetActive(on);
            if (!on) continue;
            var op = p.options[i];
            bool sel = i == drOption;
            drOptImgs[i].color = sel ? CellSelected : CellNormal;
            drOptEdges[i].effectColor = sel ? GoldActive : Brown;
            float ed = sel ? 2.5f : 1.5f;
            drOptEdges[i].effectDistance = new Vector2(ed, -ed);
            drOptTexts[i].text = FitText(op.label, 13f, 140f);
            drOptTexts[i].color = Ink;
        }

        var msgs = (kind == "spread" || kind == "aftermath" || kind == "absent" || b.msgs == null) ? null : b.msgs;
        int cnt = msgs != null ? msgs.Count : 0;
        drRowHead.text = cnt > 0 ? (choice ? "候选代表 · 点一行换一位" : "候选消息 · 点一行换代表") : "";
        for (int i = 0; i < drRows.Length; i++)
        {
            var row = drRows[i];
            bool on = i < cnt;
            if (row.root.activeSelf != on) row.root.SetActive(on);
            if (!on) continue;
            var m = msgs[i];
            bool sel = i == b.pick;
            row.bg.color = sel ? CellSelected : (i % 2 == 1 ? RowPaperB : RowPaper);
            row.swatch.color = StageSwatch(stPrep, m);
            row.l1.text = FitText(StNameRole(stPrep, m) + " · " + StageKindLine(m), 13f, 272f);
            row.l1r.text = "第 " + m.round + " 轮 · 送达 " + m.recipients;
            row.l2.text = FitText(DrBody(m), 12f, 466f);
            row.l3.text = "影响 " + Signed3(m.influence) + " · 最大变化 " + Signed3(m.max_delta) + " → " + AgentName(m.top_recipient)
                + "（" + F2(m.top_belief_before) + "→" + F2(m.top_belief_after) + "）";
        }
    }

    private string DirectorDesc(string kind, LogMessage lead, int rIdx, int venue)
    {
        var sp = stPrep;
        int t50 = log != null && log.meta != null ? log.meta.t50 : 0;
        switch (kind)
        {
            case "absent":
                return "本场景没有发生这个环节——数据里找不到对应的消息或出口。点右边其他幕继续看，或用上方页签换个场景。";
            case "outlet":
            {
                string ok = DrOutletKindOf(sp, lead);
                string t = "「" + StSenderName(sp, lead) + "」第 " + lead.round + " 轮发出"
                    + (ok == "company" ? "公告" : (ok == "independent" ? "复核结果" : "报道")) + "，送达 " + lead.recipients + " 人";
                if (lead.recipients > 1 && !string.IsNullOrEmpty(lead.top_recipient))
                    t += "；最大变化 " + Signed3(lead.max_delta) + " 落在 " + AgentName(lead.top_recipient)
                        + "（信念 " + F2(lead.top_belief_before) + " → " + F2(lead.top_belief_after) + "）";
                return t + "。点下方候选行可换一条。";
            }
            case "speech":
            case "choice":
            {
                string nm = StSenderName(sp, lead);
                string rl = RoleUnlessInName(nm, StRoleLine(sp, lead));
                string who = rl.Length > 0 ? nm + "（" + rl + "）" : nm;
                string t = "第 " + lead.round + " 轮 · " + DrVenueName(venue) + "：" + who
                    + StageKindLine(lead) + "：「" + FitText(DrBody(lead), 14f, 300f) + "」。";
                if (kind == "choice" && drPrep.options.Count > 0)
                {
                    var op = drPrep.options[drOption];
                    t += "当前选项「" + op.label + "」——按 W/S 换一种反应，点下方换一位代表。";
                }
                else t += "点下方候选行可换一位代表。";
                return t;
            }
            case "spread":
            {
                float ov = OverallMean(ScenarioRound(rIdx));
                return "第 " + (rIdx + 1) + " 轮全体平均信念 " + F2(ov) + "，"
                    + (t50 > 0 ? "第 " + t50 + " 轮首次跨过 0.6 门槛（超过一半的人开始相信）。" : "全程没有跨过 0.6 门槛。")
                    + "左边是五个群体此刻各自的均值。";
            }
            case "aftermath":
            {
                var rd = ScenarioRound(rIdx);
                float ov = OverallMean(rd);
                string t = "第 " + (rIdx + 1) + " 轮终局：全体平均 " + F2(ov) + " · " + OpinionLine(ov);
                if (DrTwoBehavior(sp)) t += "；" + DisabledMetricLabel + " " + DrOffCount(sp, rd) + " / " + sp.offTotal + " 人";
                t += t50 > 0 ? "；第 " + t50 + " 轮跨过 0.6 门槛。" : "；未跨过 0.6 门槛。";
                return t;
            }
        }
        return "";
    }

    private void RefreshDirectorBadge()
    {
        if (statusBadgeText == null) return;
        if (log == null || drPrep == null || drPrep.logObj != log || drPrep.beats.Count == 0)
        {
            statusBadgeText.text = "导演 · 准备中";
            return;
        }
        int n = drPrep.beats.Count;
        int i = Mathf.Clamp(drBeat, 0, n - 1);
        var b = drPrep.beats[i];
        string t = "导演 · 第 " + (i + 1) + "/" + n + " 幕 · " + b.act + " · " + b.title + (drPlaying ? " · 播放中" : "");
        statusBadgeText.text = FitText(t, 17f, 460f);
    }

    private void DirectorDrive()
    {
        float lt = drAnimT;
        if (drBubbleRt != null)
        {
            float pop = PopScale(lt - 0.08f);
            drBubbleRt.localScale = new Vector3(pop, pop, 1f);
            drBubbleRt.anchoredPosition = drBubbleHome + new Vector2(0f, Mathf.Sin(lt * 2.4f) * 1.5f);
            if (drBubbleBody != null)
            {
                int len = drBubbleStr != null ? drBubbleStr.Length : 0;
                int vis = Mathf.FloorToInt((lt - 0.30f) / 0.035f);
                string cur = vis <= 0 ? "" : (vis >= len ? drBubbleStr : drBubbleStr.Substring(0, vis));
                if (drBubbleBody.text != cur) drBubbleBody.text = cur;
            }
        }
        if (drDiamondRt != null)
            drDiamondRt.anchoredPosition = drDiamondHome + new Vector2(0f, Mathf.Sin(lt * 3.0f) * 3f);
        if (drSpeakerRt != null)
            drSpeakerRt.anchoredPosition = drSpeakerHome + new Vector2(0f, Mathf.Sin(lt * 2.6f) * 1.2f);
        if (drReportCard != null && drReportCard.activeSelf && drCardFills[0] != null)
        {
            float ep = EaseOut(Mathf.Clamp01((lt - 0.12f) / 0.6f));
            for (int i = 0; i < 5; i++)
                if (drCardFills[i] != null)
                    drCardFills[i].rectTransform.sizeDelta = new Vector2(DrBarW * drCardMeans[i] * ep, 14f);
        }
    }

    // ---- smoke fixture (--director-smoke) ------------------------------------------------

    private string DirectorDebugBubble()
    {
        if (string.IsNullOrEmpty(drBubbleStr)) return "none";
        return drBubbleStr.Length > 24 ? drBubbleStr.Substring(0, 24) + "…" : drBubbleStr;
    }

    private string DirectorDebugState()
    {
        return "kind=" + drCurKind
            + " lead=" + (drCurLead != null ? drCurLead.message_id + " r" + drCurLead.round + " " + drCurLead.sender : "-")
            + " bubble=" + DirectorDebugBubble()
            + " badge=" + (statusBadgeText != null ? statusBadgeText.text : "-");
    }

    private IEnumerator DirectorSmokeRoutine()
    {
        var dir = Path.Combine(Application.dataPath, "..", "capture_director");
        if (Directory.Exists(dir)) Directory.Delete(dir, true);
        Directory.CreateDirectory(dir);
        var rep = new StringBuilder();
        rep.AppendLine("repo=" + (sandboxRepo ?? "null"));
        rep.AppendLine("scenarios=" + scenarios.Count + " cur=" + (LogScenarioId() ?? "-"));
        float t0 = Time.realtimeSinceStartup;
        yield return null;
        SetMode(5);
        DirectorEnsurePrep();
        for (int i = 0; i < drPrep.beats.Count; i++)
        {
            var b = drPrep.beats[i];
            rep.AppendLine("beat=" + b.num + " " + b.act + " present=" + b.present + " kind=" + b.kind
                + " lead=" + (b.msgs != null && b.msgs.Count > 0 ? b.msgs[0].message_id + " r" + b.msgs[0].round + " x" + b.msgs.Count : "-")
                + " title=" + b.title);
        }
        var optKeys = new List<string>();
        foreach (var op in drPrep.options) optKeys.Add(op.key + ":" + op.label + "(" + op.msgs.Count + ")");
        rep.AppendLine("options=" + drPrep.options.Count + " " + string.Join(" | ", optKeys.ToArray()));
        var tabs = new List<string>();
        for (int i = 0; i < tabText.Count; i++) tabs.Add(tabText[i].text);
        rep.AppendLine("tabs=" + string.Join(" | ", tabs.ToArray()));

        drPlaying = false;
        for (int i = 0; i < drPrep.beats.Count; i++)
        {
            drBeat = i; drOption = 0; drOptMsgIdx = 0;
            DirectorRefresh();
            drAnimT = 4f;
            DirectorDrive();
            rep.AppendLine("shot" + (i + 1) + " " + DirectorDebugState() + " desc=" + drDesc.text);
            yield return Snap(dir, "dr_" + (i + 1).ToString("00") + "_" + drCurKind
                + (drCurLead != null ? "_" + drCurLead.sender : "") + ".png");
        }
        if (drPrep.options.Count > 1)
        {
            drBeat = 2;
            for (int o = 1; o < drPrep.options.Count; o++)
            {
                drOption = o; drOptMsgIdx = 0;
                DirectorRefresh();
                drAnimT = 4f;
                DirectorDrive();
                rep.AppendLine("choice_" + drPrep.options[o].key + " " + DirectorDebugState() + " desc=" + drDesc.text);
                yield return Snap(dir, "dr_03_option_" + drPrep.options[o].key + ".png");
            }
        }

        int si = ScenarioIndexById("seq_k20");
        rep.AppendLine("k20_index=" + si);
        if (si >= 0)
        {
            ActivateScenario(si);
            SetMode(5);
            DirectorEnsurePrep();
            for (int i = 0; i < drPrep.beats.Count; i++)
            {
                var b = drPrep.beats[i];
                rep.AppendLine("k20beat=" + b.num + " present=" + b.present + " kind=" + b.kind
                    + " lead=" + (b.msgs != null && b.msgs.Count > 0 ? b.msgs[0].message_id + " r" + b.msgs[0].round : "-")
                    + " title=" + b.title);
            }
            var kopt = new List<string>();
            foreach (var op in drPrep.options) kopt.Add(op.key + ":" + op.label + "(" + op.msgs.Count + ")");
            rep.AppendLine("k20options=" + string.Join(" | ", kopt.ToArray()));
            for (int i = 0; i < drPrep.beats.Count; i++)
            {
                drBeat = i; drOption = 0; drOptMsgIdx = 0;
                DirectorRefresh();
                drAnimT = 4f;
                DirectorDrive();
                rep.AppendLine("k20shot" + (i + 1) + " " + DirectorDebugState() + " desc=" + drDesc.text);
                yield return Snap(dir, "dr_k20_" + (i + 1).ToString("00") + "_" + drCurKind
                    + (drCurLead != null ? "_" + drCurLead.sender : "") + ".png");
            }
        }

        rep.AppendLine("wall=" + (Time.realtimeSinceStartup - t0).ToString("0.0", CultureInfo.InvariantCulture));
        File.WriteAllText(Path.Combine(dir, "dr_summary.txt"), rep.ToString(), Encoding.UTF8);
        Application.Quit();
    }
}
