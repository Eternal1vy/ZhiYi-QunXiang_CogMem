using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

// Sandbox editor (step 3 of the sandbox console): edit the current scenario's meta.config in the
// player (params + scheduled publish/retract interventions), keep per-scenario drafts, run the
// config through scripts/sandbox_runner.py in the background and compare the result against a
// baseline on the right. Nothing here changes engine math: it only writes the same config JSON
// the runner already accepts (runs/sandbox/jobs/player_edit.json) and reads scenario JSONs back.
public partial class LogDrivenDemo : MonoBehaviour
{
    private bool editMode;
    private GameObject editRoot;
    private EditConfig editorCfg;
    private EditConfig editorBase;
    private string editorSrcId = "";
    private readonly Dictionary<string, EditConfig> editDrafts = new Dictionary<string, EditConfig>();
    private string lastEditorResultId = "";
    private string cmpAId = "";
    private string cmpBId = "";
    private bool sandboxFromEditor;
    private bool editorSmoke;
    private string editorSelIvId = "";
    private float editorPending;
    private bool editorDragging;
    private ESlider dragSlider;
    private bool editorRebuilding;

    private class EHit
    {
        public RectTransform rt;
        public Action onClick;
    }

    private class ESlider
    {
        public string key;
        public RectTransform rt;
        public float trackLeft = 6f, trackW, min, max, step;
        public bool isInt, enabled;
        public RectTransform fillRt, knobRt;
        public Text valueText;
        public string fmt;
        public Action<float> set;
    }

    private readonly List<EHit> eHits = new List<EHit>();
    private readonly List<ESlider> eSliders = new List<ESlider>();
    private readonly Dictionary<string, Image> eChipImgs = new Dictionary<string, Image>();
    private readonly Dictionary<string, Text> eChipTexts = new Dictionary<string, Text>();
    private readonly Dictionary<string, InputField> eInputs = new Dictionary<string, InputField>();
    private Text eSummaryText, eRunText, eOutIdText, eTotalText, eCmpNoteText;
    private Image eRunImg;

    private static readonly Color EdInkSoft = new Color(0.20f, 0.16f, 0.12f, 1f);
    private static readonly Color EdCmpA = new Color(0.32f, 0.22f, 0.12f, 1f);
    private static readonly Color EdCmpB = new Color(0.22f, 0.42f, 0.66f, 1f);
    private static readonly Color EdInputBg = new Color(1f, 0.985f, 0.95f, 1f);
    private static readonly Color EdWarn = new Color(0.72f, 0.20f, 0.14f, 1f);
    private static readonly string[] EventTargets =
    {
        "e01_prebunk", "e02_engineer_leak", "e03_media_story", "e04_journalist_question", "e05_company_clarify",
        "e06_user_disables", "e07_analyst_audit", "e08_media_followup", "e09_company_debunk", "e10_audit_result",
        "e11_user_residual", "e12_final_announcement", "e13_platform_takedown"
    };
    // Fallbacks matching the default smartwatch pack (scenarios/packs/smartwatch_privacy.json); a
    // scenario JSON that carries meta.outlets / meta.streams / meta.eventIds overrides them.
    private static readonly string[] DefaultStreamTargets = { "e03_media_story", "independent_lab", "multi_source" };
    private static readonly LogOutletInfo[] DefaultOutlets =
    {
        new LogOutletInfo { id = "tech_daily", label = "科技日报", kind = "media", reach = 0.85f, credibility = 0.55f },
        new LogOutletInfo { id = "company_blog", label = "公司公告", kind = "company", reach = 0.90f, credibility = 0.35f },
        new LogOutletInfo { id = "independent_lab", label = "独立安全实验室", kind = "independent", reach = 0.50f, credibility = 0.90f },
    };

    private LogMeta ActiveMeta()
    {
        return log != null ? log.meta : null;
    }

    private string KnobLabel(string key, string fallback)
    {
        var m = ActiveMeta();
        if (m != null && m.knobs != null)
            foreach (var k in m.knobs)
                if (k != null && k.key == key && !string.IsNullOrEmpty(k.label)) return k.label;
        return fallback;
    }

    private string OutletLabel(string id)
    {
        var o = FindOutlet(MetaOutlets(ActiveMeta()), id);
        return o != null && !string.IsNullOrEmpty(o.label) ? o.label : id;
    }

    private string StreamLabel(string id)
    {
        var m = ActiveMeta();
        if (m != null && m.streams != null)
            foreach (var s in m.streams)
                if (s != null && s.id == id)
                    return !string.IsNullOrEmpty(s.label) ? s.label : (!string.IsNullOrEmpty(s.note) ? s.note : id);
        if (id == "e03_media_story" || id == "e02_news") return "首发报道重复";
        if (id == "multi_source") return "多来源交替";
        if (id == "independent_lab" || id == "lab_test") return "独立复核";
        return id;
    }

    private string TargetLabel(string t)
    {
        if (string.IsNullOrEmpty(t)) return "";
        if (t.StartsWith("iv:", StringComparison.Ordinal))
        {
            string pid = t.Substring(3);
            if (editorCfg != null)
                foreach (var iv in editorCfg.ivs)
                    if (iv.id == pid) return "第 " + iv.round + " 轮的" + iv.Title();
            return "本配置的发布";
        }
        var m = ActiveMeta();
        if (m != null && m.streams != null)
            foreach (var s in m.streams)
                if (s != null && s.id == t) return StreamLabel(t);
        return EventLabel(t);
    }

    private static string PersonShort(string aid)
    {
        if (string.IsNullOrEmpty(aid)) return "—";
        int dash = aid.IndexOf('-');
        if (dash > 0 && dash < aid.Length - 1)
        {
            int gi = Array.IndexOf(GroupIds, aid.Substring(0, dash));
            if (gi >= 0) return GroupLabels[gi] + aid.Substring(dash + 1) + "号";
        }
        return aid;
    }

    private string EditorShort()
    {
        if (log != null && log.meta != null && !string.IsNullOrEmpty(log.meta.shortName)) return log.meta.shortName;
        return "当前场景";
    }

    private string IvHead(EditIv iv)
    {
        return "第 " + iv.round + " 轮 · " + iv.Title();
    }

    private string IvPreview(EditIv iv)
    {
        if (iv.action == "retract") return "撤回 → " + TargetLabel(iv.target);
        string t = (iv.text ?? "").Replace("\n", " ").Trim();
        if (t.Length > 28) t = t.Substring(0, 28) + "…";
        string head = iv.via == "media"
            ? ("媒体 · " + OutletLabel(iv.outletId))
            : ("个体 · " + PersonShort(iv.sender) + (iv.visibility == "private" ? " 私密给 " + iv.recipients.Count + " 人" : " 公开"));
        return head + " · " + (t.Length > 0 ? t : "（正文为空）");
    }

    private static LogOutletInfo[] MetaOutlets(LogMeta meta)
    {
        return meta != null && meta.outlets != null && meta.outlets.Length > 0 ? meta.outlets : DefaultOutlets;
    }

    private static string DefaultOutletId(LogMeta meta)
    {
        var os = MetaOutlets(meta);
        return os.Length > 0 && os[0] != null ? os[0].id : "tech_daily";
    }

    private static bool HasOutlet(LogMeta meta, string id)
    {
        foreach (var o in MetaOutlets(meta)) if (o != null && o.id == id) return true;
        return false;
    }

    private static LogOutletInfo FindOutlet(LogOutletInfo[] outlets, string id)
    {
        foreach (var o in outlets) if (o != null && o.id == id) return o;
        return null;
    }

    private static string[] MetaStreamIds(LogMeta meta)
    {
        if (meta != null && meta.streams != null && meta.streams.Length > 0)
        {
            var ids = new List<string>();
            foreach (var s in meta.streams) if (s != null && !string.IsNullOrEmpty(s.id)) ids.Add(s.id);
            ids.Sort(StringComparer.Ordinal);
            if (ids.Count > 0) return ids.ToArray();
        }
        return DefaultStreamTargets;
    }

    private static string DefaultStreamTarget(LogMeta meta)
    {
        var ids = MetaStreamIds(meta);
        return ids.Length > 0 ? ids[0] : "e03_media_story";
    }

    private static string[] MetaEventIds(LogMeta meta)
    {
        return meta != null && meta.eventIds != null && meta.eventIds.Length > 0 ? meta.eventIds : EventTargets;
    }

    private static string TrimZero(float v)
    {
        return v.ToString("0.00", CultureInfo.InvariantCulture).TrimStart('0');
    }

    // Largest font size in [min, max] whose estimated width fits a chip of width w.
    private static int FitChipFont(string s, float w, int max, int min)
    {
        for (int fs = max; fs > min; fs--)
        {
            float est = 0f;
            foreach (char ch in s) est += ch >= 0x2E80 ? fs : (ch == ' ' ? fs * 0.32f : fs * 0.58f);
            if (est <= w - 6f) return fs;
        }
        return min;
    }

    // ---- model ---------------------------------------------------------------------------

    private class EditConfig
    {
        public string baseId = "seed_b6";
        public int seed, rounds = 30;
        public float basePublicRate = 0.2f, peerPressure, microMacroCoupling = 1f, selectiveExposure = 1f;
        public string seedGroup;
        public int seedCount;
        public bool hasSeedBelief;
        public float seedBelief;
        public int mediaRepetition = 1;
        public bool hasStoryCred;
        public float storyCred;
        public int multiSourceRounds;
        public bool hasMultiSourceCred;
        public float multiSourceCred;
        public readonly int[] counts = { 6, 6, 4, 28, 6 };
        public readonly float[] beliefs = { 0.2f, 0.25f, 0.2f, 0.15f, 0.2f };
        public readonly List<EditIv> ivs = new List<EditIv>();

        public int TotalAgents()
        {
            int t = 0;
            for (int i = 0; i < 5; i++) t += counts[i];
            return t;
        }

        public List<string> AgentIds()
        {
            var ids = new List<string>();
            for (int g = 0; g < 5; g++)
                for (int n = 1; n <= counts[g]; n++)
                    ids.Add(GroupIds[g] + "-" + n.ToString(CultureInfo.InvariantCulture));
            return ids;
        }

        public string ToJson()
        {
            var sb = new StringBuilder();
            sb.Append("{\"base\":").Append(JStr(baseId));
            sb.Append(",\"seed\":").Append(seed);
            sb.Append(",\"rounds\":").Append(rounds);
            sb.Append(",\"base_public_rate\":").Append(JNum(basePublicRate));
            sb.Append(",\"peer_pressure\":").Append(JNum(peerPressure));
            sb.Append(",\"micro_macro_coupling\":").Append(JNum(microMacroCoupling));
            sb.Append(",\"selective_exposure\":").Append(JNum(selectiveExposure));
            sb.Append(",\"seed_group\":").Append(seedGroup == null ? "null" : JStr(seedGroup));
            sb.Append(",\"seed_count\":").Append(seedCount > 0 ? seedCount.ToString(CultureInfo.InvariantCulture) : "null");
            sb.Append(",\"seed_belief\":").Append(hasSeedBelief ? JNum(seedBelief) : "null");
            sb.Append(",\"media_repetition\":").Append(mediaRepetition);
            sb.Append(",\"story_credibility\":").Append(hasStoryCred ? JNum(storyCred) : "null");
            sb.Append(",\"multi_source_rounds\":").Append(multiSourceRounds);
            sb.Append(",\"multi_source_credibility\":").Append(hasMultiSourceCred ? JNum(multiSourceCred) : "null");
            sb.Append(",\"groups\":{");
            for (int i = 0; i < 5; i++)
            {
                if (i > 0) sb.Append(",");
                sb.Append(JStr(GroupIds[i])).Append(":{\"count\":").Append(counts[i]).Append(",\"initial_belief\":").Append(JNum(beliefs[i])).Append("}");
            }
            sb.Append("},\"interventions\":[");
            for (int i = 0; i < ivs.Count; i++)
            {
                if (i > 0) sb.Append(",");
                sb.Append(ivs[i].ToJson());
            }
            sb.Append("]}");
            return sb.ToString();
        }

        public EditConfig Clone()
        {
            var c = new EditConfig();
            c.baseId = baseId; c.seed = seed; c.rounds = rounds;
            c.basePublicRate = basePublicRate; c.peerPressure = peerPressure;
            c.microMacroCoupling = microMacroCoupling; c.selectiveExposure = selectiveExposure;
            c.seedGroup = seedGroup; c.seedCount = seedCount; c.hasSeedBelief = hasSeedBelief; c.seedBelief = seedBelief;
            c.mediaRepetition = mediaRepetition; c.hasStoryCred = hasStoryCred; c.storyCred = storyCred;
            c.multiSourceRounds = multiSourceRounds; c.hasMultiSourceCred = hasMultiSourceCred; c.multiSourceCred = multiSourceCred;
            for (int i = 0; i < 5; i++) { c.counts[i] = counts[i]; c.beliefs[i] = beliefs[i]; }
            foreach (var iv in ivs) c.ivs.Add(iv.Clone());
            return c;
        }

        public static EditConfig FromJson(string json, LogMeta meta)
        {
            var o = MiniJson.Parse(json) as Dictionary<string, object>;
            if (o == null) return null;
            var c = new EditConfig();
            c.baseId = JGetStr(o, "base", "seed_b6");
            c.seed = JGetInt(o, "seed", 0);
            c.rounds = Mathf.Clamp(JGetInt(o, "rounds", 30), 1, 60);
            c.basePublicRate = JGetFlt(o, "base_public_rate", 0.2f);
            c.peerPressure = JGetFlt(o, "peer_pressure", 0f);
            c.microMacroCoupling = JGetFlt(o, "micro_macro_coupling", 1f);
            c.selectiveExposure = JGetFlt(o, "selective_exposure", 1f);
            c.seedGroup = JGetStrOrNull(o, "seed_group");
            if (c.seedGroup != null && Array.IndexOf(GroupIds, c.seedGroup) < 0) c.seedGroup = null;
            c.seedCount = JGetInt(o, "seed_count", -1);
            if (c.seedCount < 0) c.seedCount = 0;
            float sb;
            if (JTryFlt(o, "seed_belief", out sb)) { c.hasSeedBelief = true; c.seedBelief = sb; }
            c.mediaRepetition = Mathf.Clamp(JGetInt(o, "media_repetition", 1), 1, c.rounds);
            float sc;
            if (JTryFlt(o, "story_credibility", out sc)) { c.hasStoryCred = true; c.storyCred = sc; }
            c.multiSourceRounds = Mathf.Clamp(JGetInt(o, "multi_source_rounds", 0), 0, c.rounds);
            float mc;
            if (JTryFlt(o, "multi_source_credibility", out mc)) { c.hasMultiSourceCred = true; c.multiSourceCred = mc; }
            var g = o.ContainsKey("groups") ? o["groups"] as Dictionary<string, object> : null;
            if (g != null)
            {
                for (int i = 0; i < 5; i++)
                {
                    var go = g.ContainsKey(GroupIds[i]) ? g[GroupIds[i]] as Dictionary<string, object> : null;
                    if (go == null) continue;
                    c.counts[i] = Mathf.Clamp(JGetInt(go, "count", c.counts[i]), 1, 60);
                    c.beliefs[i] = Mathf.Clamp(JGetFlt(go, "initial_belief", c.beliefs[i]), 0f, 1f);
                }
            }
            var list = o.ContainsKey("interventions") ? o["interventions"] as List<object> : null;
            if (list != null)
            {
                for (int i = 0; i < list.Count; i++)
                {
                    var d = list[i] as Dictionary<string, object>;
                    if (d != null) c.ivs.Add(EditIv.FromJson(d, i, meta));
                }
            }
            if (c.seedGroup != null)
            {
                int gi = Array.IndexOf(GroupIds, c.seedGroup);
                if (c.seedCount <= 0 || c.seedCount > c.counts[gi]) c.seedCount = c.counts[gi];
                if (!c.hasSeedBelief) { c.hasSeedBelief = true; c.seedBelief = 0.85f; }
            }
            else { c.seedCount = 0; c.hasSeedBelief = false; }
            return c;
        }
    }

    private class EditIv
    {
        public string id = "iv01";
        public string action = "publish";
        public int round = 1;
        public string via = "media";
        public string outletId = "tech_daily";
        public string text = "";
        public float stance;
        public bool hasCred;
        public float cred = 0.55f;
        public string kind = "";
        public string sdqc = "";
        public string sender = "A-1";
        public string visibility = "public";
        public readonly List<string> recipients = new List<string>();
        public string target = "e03_media_story";

        public string Title()
        {
            if (action == "retract") return "撤回";
            if (via == "media") return "媒体发布";
            return visibility == "private" ? "个体发布 · 私密" : "个体发布 · 公开";
        }

        public string ToJson()
        {
            var sb = new StringBuilder();
            sb.Append("{\"id\":").Append(JStr(id));
            sb.Append(",\"action\":").Append(JStr(action));
            sb.Append(",\"round\":").Append(round);
            if (action == "retract")
            {
                sb.Append(",\"target\":").Append(JStr(target));
            }
            else
            {
                sb.Append(",\"via\":").Append(JStr(via));
                if (via == "media")
                {
                    sb.Append(",\"outlet_id\":").Append(JStr(outletId));
                    sb.Append(",\"text\":").Append(JStr(text ?? ""));
                    sb.Append(",\"stance\":").Append(JNum(stance));
                    sb.Append(",\"credibility\":").Append(hasCred ? JNum(cred) : "null");
                    sb.Append(",\"kind\":").Append(JStr(string.IsNullOrEmpty(kind) ? "media" : kind));
                    sb.Append(",\"sdqc\":").Append(string.IsNullOrEmpty(sdqc) ? "null" : JStr(sdqc));
                }
                else
                {
                    sb.Append(",\"sender\":").Append(JStr(sender));
                    sb.Append(",\"visibility\":").Append(JStr(visibility));
                    sb.Append(",\"recipients\":[");
                    for (int i = 0; i < recipients.Count; i++)
                    {
                        if (i > 0) sb.Append(",");
                        sb.Append(JStr(recipients[i]));
                    }
                    sb.Append("],\"text\":").Append(JStr(text ?? ""));
                    sb.Append(",\"stance\":").Append(JNum(stance));
                    sb.Append(",\"credibility\":").Append(hasCred ? JNum(cred) : "null");
                    sb.Append(",\"kind\":").Append(JStr(string.IsNullOrEmpty(kind) ? "comment" : kind));
                    sb.Append(",\"sdqc\":").Append(string.IsNullOrEmpty(sdqc) ? "null" : JStr(sdqc));
                    sb.Append(",\"channel\":").Append(JStr(visibility == "private" ? "private" : "public"));
                }
            }
            sb.Append("}");
            return sb.ToString();
        }

        public EditIv Clone()
        {
            var c = new EditIv();
            c.id = id; c.action = action; c.round = round; c.via = via; c.outletId = outletId;
            c.text = text; c.stance = stance; c.hasCred = hasCred; c.cred = cred; c.kind = kind; c.sdqc = sdqc;
            c.sender = sender; c.visibility = visibility; c.target = target;
            foreach (var r in recipients) c.recipients.Add(r);
            return c;
        }

        public static EditIv FromJson(Dictionary<string, object> o, int index, LogMeta meta)
        {
            var iv = new EditIv();
            iv.id = JGetStr(o, "id", "iv" + (index + 1).ToString("00"));
            iv.action = JGetStr(o, "action", "publish") == "retract" ? "retract" : "publish";
            iv.round = Mathf.Max(1, JGetInt(o, "round", 1));
            if (iv.action == "retract")
            {
                iv.target = JGetStr(o, "target", DefaultStreamTarget(meta));
                return iv;
            }
            iv.via = JGetStr(o, "via", "media") == "agent" ? "agent" : "media";
            iv.text = JGetStr(o, "text", "");
            iv.stance = Mathf.Clamp(JGetFlt(o, "stance", 0f), 0f, 1f);
            float cr;
            if (JTryFlt(o, "credibility", out cr)) { iv.hasCred = true; iv.cred = cr; }
            iv.sdqc = JGetStr(o, "sdqc", "");
            if (iv.via == "media")
            {
                iv.outletId = JGetStr(o, "outlet_id", DefaultOutletId(meta));
                if (!HasOutlet(meta, iv.outletId)) iv.outletId = DefaultOutletId(meta);
                iv.kind = JGetStr(o, "kind", "media");
            }
            else
            {
                iv.kind = JGetStr(o, "kind", "comment");
                iv.sender = JGetStr(o, "sender", "A-1");
                iv.visibility = JGetStr(o, "visibility", "public") == "private" ? "private" : "public";
                var rc = o.ContainsKey("recipients") ? o["recipients"] as List<object> : null;
                if (rc != null) foreach (var r in rc) { var s = r as string; if (s != null) iv.recipients.Add(s); }
                iv.cred = 0.5f;
            }
            return iv;
        }
    }

    // ---- tiny JSON reader (only used for meta.config of a scenario file) -------------------

    private static class MiniJson
    {
        public static object Parse(string s)
        {
            int i = 0;
            return ParseValue(s, ref i);
        }

        private static void Ws(string s, ref int i)
        {
            while (i < s.Length && (s[i] == ' ' || s[i] == '\t' || s[i] == '\n' || s[i] == '\r' || s[i] == '\uFEFF')) i++;
        }

        private static object ParseValue(string s, ref int i)
        {
            Ws(s, ref i);
            if (i >= s.Length) return null;
            char c = s[i];
            if (c == '{')
            {
                var d = new Dictionary<string, object>();
                i++;
                Ws(s, ref i);
                if (i < s.Length && s[i] == '}') { i++; return d; }
                while (i < s.Length)
                {
                    Ws(s, ref i);
                    if (i >= s.Length || s[i] != '"') break;
                    string key = ParseString(s, ref i);
                    Ws(s, ref i);
                    if (i < s.Length && s[i] == ':') i++;
                    d[key] = ParseValue(s, ref i);
                    Ws(s, ref i);
                    if (i < s.Length && s[i] == ',') { i++; continue; }
                    if (i < s.Length && s[i] == '}') { i++; break; }
                    break;
                }
                return d;
            }
            if (c == '[')
            {
                var l = new List<object>();
                i++;
                Ws(s, ref i);
                if (i < s.Length && s[i] == ']') { i++; return l; }
                while (i < s.Length)
                {
                    l.Add(ParseValue(s, ref i));
                    Ws(s, ref i);
                    if (i < s.Length && s[i] == ',') { i++; continue; }
                    if (i < s.Length && s[i] == ']') { i++; break; }
                    break;
                }
                return l;
            }
            if (c == '"') return ParseString(s, ref i);
            if (string.CompareOrdinal(s, i, "true", 0, 4) == 0) { i += 4; return true; }
            if (string.CompareOrdinal(s, i, "false", 0, 5) == 0) { i += 5; return false; }
            if (string.CompareOrdinal(s, i, "null", 0, 4) == 0) { i += 4; return null; }
            int st = i;
            while (i < s.Length && "+-0123456789.eE".IndexOf(s[i]) >= 0) i++;
            double dbl;
            if (i > st && double.TryParse(s.Substring(st, i - st), NumberStyles.Float, CultureInfo.InvariantCulture, out dbl)) return dbl;
            return null;
        }

        private static string ParseString(string s, ref int i)
        {
            var sb = new StringBuilder();
            i++;
            while (i < s.Length)
            {
                char c = s[i++];
                if (c == '"') break;
                if (c == '\\' && i < s.Length)
                {
                    char e = s[i++];
                    switch (e)
                    {
                        case 'n': sb.Append('\n'); break;
                        case 'r': sb.Append('\r'); break;
                        case 't': sb.Append('\t'); break;
                        case 'b': sb.Append('\b'); break;
                        case 'f': sb.Append('\f'); break;
                        case 'u':
                            if (i + 4 <= s.Length)
                            {
                                int code;
                                if (int.TryParse(s.Substring(i, 4), NumberStyles.HexNumber, CultureInfo.InvariantCulture, out code))
                                {
                                    sb.Append((char)code);
                                    i += 4;
                                }
                            }
                            break;
                        default: sb.Append(e); break;
                    }
                }
                else sb.Append(c);
            }
            return sb.ToString();
        }
    }

    private static string JStr(string s)
    {
        if (s == null) return "null";
        var sb = new StringBuilder("\"");
        foreach (char c in s)
        {
            switch (c)
            {
                case '"': sb.Append("\\\""); break;
                case '\\': sb.Append("\\\\"); break;
                case '\n': sb.Append("\\n"); break;
                case '\r': sb.Append("\\r"); break;
                case '\t': sb.Append("\\t"); break;
                default:
                    if (c < 0x20) sb.Append("\\u").Append(((int)c).ToString("x4", CultureInfo.InvariantCulture));
                    else sb.Append(c);
                    break;
            }
        }
        sb.Append("\"");
        return sb.ToString();
    }

    private static string JNum(float v)
    {
        float r = Mathf.Round(v * 10000f) / 10000f;
        if (r == 0f) r = 0f;
        return r.ToString("0.####", CultureInfo.InvariantCulture);
    }

    private static string JGetStr(Dictionary<string, object> o, string k, string def)
    {
        object v;
        if (o != null && o.TryGetValue(k, out v))
        {
            var s = v as string;
            if (s != null) return s;
        }
        return def;
    }

    private static string JGetStrOrNull(Dictionary<string, object> o, string k)
    {
        object v;
        if (o != null && o.TryGetValue(k, out v)) return v as string;
        return null;
    }

    private static int JGetInt(Dictionary<string, object> o, string k, int def)
    {
        object v;
        if (o != null && o.TryGetValue(k, out v) && v is double)
        {
            double d = (double)v;
            if (d == Math.Floor(d)) return (int)d;
        }
        return def;
    }

    private static bool JTryFlt(Dictionary<string, object> o, string k, out float f)
    {
        object v;
        if (o != null && o.TryGetValue(k, out v) && v is double) { f = (float)(double)v; return true; }
        f = 0f;
        return false;
    }

    private static float JGetFlt(Dictionary<string, object> o, string k, float def)
    {
        float f;
        return JTryFlt(o, k, out f) ? f : def;
    }

    private static string ExtractConfigJson(string raw)
    {
        if (string.IsNullOrEmpty(raw)) return null;
        int k = raw.IndexOf("\"config\":", StringComparison.Ordinal);
        if (k < 0) return null;
        int i = k + 9;
        while (i < raw.Length && char.IsWhiteSpace(raw[i])) i++;
        if (i >= raw.Length || raw[i] != '{') return null;
        int depth = 0;
        bool inStr = false;
        for (int j = i; j < raw.Length; j++)
        {
            char c = raw[j];
            if (inStr)
            {
                if (c == '\\') j++;
                else if (c == '"') inStr = false;
            }
            else if (c == '"') inStr = true;
            else if (c == '{') depth++;
            else if (c == '}')
            {
                depth--;
                if (depth == 0) return raw.Substring(i, j - i + 1);
            }
        }
        return null;
    }

    // ---- editor data flow -----------------------------------------------------------------

    private EditConfig LoadConfigForScenario(string scenarioId)
    {
        int idx = ScenarioIndexById(scenarioId);
        if (idx < 0) return null;
        var sc = scenarios[idx];
        string full = null;
        if (!string.IsNullOrEmpty(sandboxRepo) && !string.IsNullOrEmpty(sc.sourceRel))
            full = Path.Combine(sandboxRepo, sc.sourceRel);
        if ((string.IsNullOrEmpty(full) || !File.Exists(full)) && !sc.fromSandbox)
            full = Path.Combine(Application.streamingAssetsPath, "scenarios", Path.GetFileName(sc.sourceRel ?? ""));
        try
        {
            if (string.IsNullOrEmpty(full) || !File.Exists(full)) return null;
            string raw = File.ReadAllText(full, Encoding.UTF8);
            string cfgJson = ExtractConfigJson(raw);
            if (cfgJson == null) return null;
            return EditConfig.FromJson(cfgJson, sc.log != null ? sc.log.meta : null);
        }
        catch (Exception) { return null; }
    }

    private void LoadEditorForCurrent()
    {
        string id = LogScenarioId();
        if (string.IsNullOrEmpty(id)) { editorSrcId = ""; editorCfg = null; editorBase = null; return; }
        if (id == editorSrcId && editorCfg != null) return;
        if (editMode && editorCfg != null && !string.IsNullOrEmpty(editorSrcId) && editorSrcId != id)
            editDrafts[editorSrcId] = editorCfg;
        editorSrcId = id;
        editorSelIvId = "";
        editorBase = LoadConfigForScenario(id);
        EditConfig draft;
        if (editDrafts.TryGetValue(id, out draft) && draft != null)
        {
            // drafts were cloned from the same file; keep the freshly read base for the diff
            editorCfg = draft;
        }
        else editorCfg = editorBase != null ? editorBase.Clone() : null;
    }

    private static bool SameF(float a, float b) { return Mathf.Abs(a - b) < 1e-5f; }
    private static string Num(float v)
    {
        float r = Mathf.Round(v * 1000f) / 1000f;
        return r.ToString("0.###", CultureInfo.InvariantCulture);
    }

    private List<string> EdDiff(EditConfig c, EditConfig b)
    {
        var r = new List<string>();
        if (c == null || b == null) return r;
        if (c.seed != b.seed) r.Add("随机种子 " + b.seed + "→" + c.seed);
        if (c.rounds != b.rounds) r.Add("总轮数 " + b.rounds + "→" + c.rounds);
        if (!SameF(c.basePublicRate, b.basePublicRate)) r.Add("公开发声率 " + Num(b.basePublicRate) + "→" + Num(c.basePublicRate));
        if (!SameF(c.peerPressure, b.peerPressure)) r.Add("同伴压力 " + Num(b.peerPressure) + "→" + Num(c.peerPressure));
        if (!SameF(c.microMacroCoupling, b.microMacroCoupling)) r.Add("耦合 " + Num(b.microMacroCoupling) + "→" + Num(c.microMacroCoupling));
        if (!SameF(c.selectiveExposure, b.selectiveExposure)) r.Add("选择性接触 " + Num(b.selectiveExposure) + "→" + Num(c.selectiveExposure));
        if ((c.seedGroup ?? "") != (b.seedGroup ?? "")) r.Add("种子组 " + (b.seedGroup ?? "无") + "→" + (c.seedGroup ?? "无"));
        if (c.seedCount != b.seedCount)
            r.Add("种子人数 " + (b.seedCount == 0 ? "无" : b.seedCount.ToString(CultureInfo.InvariantCulture)) + "→"
                + (c.seedCount == 0 ? "无" : c.seedCount.ToString(CultureInfo.InvariantCulture)));
        if (c.hasSeedBelief != b.hasSeedBelief || (c.hasSeedBelief && !SameF(c.seedBelief, b.seedBelief)))
            r.Add("种子信念 " + (b.hasSeedBelief ? Num(b.seedBelief) : "无") + "→" + (c.hasSeedBelief ? Num(c.seedBelief) : "无"));
        if (c.mediaRepetition != b.mediaRepetition)
            r.Add(KnobLabel("media_repetition", "首发报道重复轮数") + " " + b.mediaRepetition + "→" + c.mediaRepetition);
        if (c.hasStoryCred != b.hasStoryCred || (c.hasStoryCred && !SameF(c.storyCred, b.storyCred)))
            r.Add(KnobLabel("story_credibility", "首发报道可信度") + " " + (b.hasStoryCred ? Num(b.storyCred) : "默认") + "→" + (c.hasStoryCred ? Num(c.storyCred) : "默认"));
        if (c.multiSourceRounds != b.multiSourceRounds)
            r.Add(KnobLabel("multi_source_rounds", "多来源交替轮数") + " " + b.multiSourceRounds + "→" + c.multiSourceRounds);
        if (c.hasMultiSourceCred != b.hasMultiSourceCred || (c.hasMultiSourceCred && !SameF(c.multiSourceCred, b.multiSourceCred)))
            r.Add(KnobLabel("multi_source_credibility", "第二来源可信度") + " " + (b.hasMultiSourceCred ? Num(b.multiSourceCred) : "默认") + "→" + (c.hasMultiSourceCred ? Num(c.multiSourceCred) : "默认"));
        for (int i = 0; i < 5; i++)
        {
            string g = GroupIds[i];
            if (c.counts[i] != b.counts[i]) r.Add(g + "组人数 " + b.counts[i] + "→" + c.counts[i]);
            if (!SameF(c.beliefs[i], b.beliefs[i])) r.Add(g + "组初值 " + Num(b.beliefs[i]) + "→" + Num(c.beliefs[i]));
        }
        if (c.ivs.Count > 0)
        {
            int pub = 0, ret = 0;
            foreach (var iv in c.ivs) { if (iv.action == "retract") ret++; else pub++; }
            string extra = pub > 0 && ret > 0 ? "发布 " + pub + " / 撤回 " + ret : (pub > 0 ? "发布 " + pub : "撤回 " + ret);
            r.Add("干预 " + c.ivs.Count + " 条（" + extra + "）");
        }
        return r;
    }

    private void SyncEditorValues()
    {
        if (editRoot == null) return;
        RebuildEditor();
    }

    // ---- editor input plumbing ------------------------------------------------------------

    private void EnsureEventSystem()
    {
        if (UnityEngine.EventSystems.EventSystem.current != null) return;
        var go = new GameObject("EventSystem");
        go.AddComponent<UnityEngine.EventSystems.EventSystem>();
        go.AddComponent<StandaloneInputModule>();
    }

    private void BuildEditRoot()
    {
        var go = new GameObject("EditRoot");
        go.transform.SetParent(canvas.transform, false);
        var rt = go.AddComponent<RectTransform>();
        rt.anchorMin = Vector2.zero; rt.anchorMax = Vector2.one; rt.offsetMin = Vector2.zero; rt.offsetMax = Vector2.zero;
        editRoot = go;
        go.SetActive(false);
    }

    private bool TypingInField()
    {
        var es = UnityEngine.EventSystems.EventSystem.current;
        if (es == null) return false;
        var go = es.currentSelectedGameObject;
        if (go == null) return false;
        var f = go.GetComponent<InputField>();
        return f != null && f.isFocused;
    }

    private void CommitFocusedField()
    {
        var es = UnityEngine.EventSystems.EventSystem.current;
        if (es == null) return;
        var go = es.currentSelectedGameObject;
        if (go == null) return;
        var f = go.GetComponent<InputField>();
        if (f != null && f.isFocused) f.DeactivateInputField();
        es.SetSelectedGameObject(null);
    }

    private void FocusField(InputField f)
    {
        if (f == null || UnityEngine.EventSystems.EventSystem.current == null) return;
        UnityEngine.EventSystems.EventSystem.current.SetSelectedGameObject(f.gameObject);
        f.ActivateInputField();
    }

    private void UpdateEditorInput()
    {
        if (dragSlider != null)
        {
            if (Input.GetMouseButton(0))
            {
                if (dragSlider.enabled)
                {
                    Vector2 local;
                    if (RectTransformUtility.ScreenPointToLocalPointInRectangle(dragSlider.rt, Input.mousePosition, null, out local))
                    {
                        float pct = Mathf.Clamp01((local.x - dragSlider.trackLeft) / dragSlider.trackW);
                        ApplySlider(dragSlider, dragSlider.min + pct * (dragSlider.max - dragSlider.min));
                        RefreshEditSummary();
                    }
                }
                return;
            }
            dragSlider = null;
            editorDragging = false;
            editorPending = Time.realtimeSinceStartup;
            return;
        }
        if (Input.GetMouseButtonDown(0))
        {
            Vector2 sp = Input.mousePosition;
            for (int i = eSliders.Count - 1; i >= 0; i--)
            {
                var s = eSliders[i];
                if (s.rt == null) continue;
                if (RectTransformUtility.RectangleContainsScreenPoint(s.rt, sp, null))
                {
                    if (!s.enabled) return;
                    CommitFocusedField();
                    editorDragging = true;
                    Vector2 local;
                    if (RectTransformUtility.ScreenPointToLocalPointInRectangle(s.rt, sp, null, out local))
                    {
                        dragSlider = s;
                        float pct = Mathf.Clamp01((local.x - s.trackLeft) / s.trackW);
                        ApplySlider(s, s.min + pct * (s.max - s.min));
                        RefreshEditSummary();
                    }
                    return;
                }
            }
        }
    }

    private void HandleEditorClick(Vector2 sp)
    {
        if (dragSlider != null) return;
        for (int i = eHits.Count - 1; i >= 0; i--)
        {
            var h = eHits[i];
            if (h.rt == null) continue;
            if (RectTransformUtility.RectangleContainsScreenPoint(h.rt, sp, null))
            {
                CommitFocusedField();
                if (h.onClick != null) h.onClick();
                return;
            }
        }
        CommitFocusedField();
    }

    private void PumpEditor()
    {
        if (editorPending <= 0f) return;
        if (editorDragging || dragSlider != null) return;
        if (Time.realtimeSinceStartup - editorPending < 0.06f) return;
        if (TypingInField()) return;
        RebuildEditor();
    }

    // ---- editor widgets -------------------------------------------------------------------

    private void EHitAdd(RectTransform rt, Action onClick)
    {
        var h = new EHit();
        h.rt = rt;
        h.onClick = onClick;
        eHits.Add(h);
    }

    private GameObject ECard(Transform parent, string name, Color color, float x, float y, float w, float h)
    {
        var go = PanelAtTL(parent, name, color, x, y, w, h);
        var e = go.AddComponent<Outline>();
        e.effectColor = Brown; e.effectDistance = new Vector2(2f, -2f); e.useGraphicAlpha = true;
        return go;
    }

    private Image ChipEx(Transform parent, string name, string label, float x, float y, float w, float h, Action onClick,
        int fontSize, bool active, Color activeColor, Color idleColor, Color activeText, Color idleText, float edge = 1.5f)
    {
        var go = PanelAtTL(parent, name, active ? activeColor : idleColor, x, y, w, h);
        var e = go.AddComponent<Outline>();
        e.effectColor = Brown; e.effectDistance = new Vector2(edge, -edge); e.useGraphicAlpha = true;
        var img = go.GetComponent<Image>();
        var t = TextAtTL(go.transform, "Label", label, fontSize, active ? activeText : idleText, TextAnchor.MiddleCenter, 0f, 1f, w, h - 2f);
        t.horizontalOverflow = HorizontalWrapMode.Overflow;
        eChipImgs[name] = img;
        eChipTexts[name] = t;
        if (onClick != null) EHitAdd((RectTransform)go.transform, onClick);
        return img;
    }

    private Image MakeChip(Transform parent, string name, string label, float x, float y, float w, float h, Action onClick, int fontSize = 14)
    {
        return ChipEx(parent, name, label, x, y, w, h, onClick, fontSize, false, GoldActive, Parchment, Color.white, Ink);
    }

    private void SetChipActive(string name, bool active)
    {
        Image img;
        Text tt;
        if (!eChipImgs.TryGetValue(name, out img) || img == null) return;
        img.color = active ? GoldActive : Parchment;
        if (eChipTexts.TryGetValue(name, out tt) && tt != null) tt.color = active ? Color.white : Ink;
    }

    private InputField EInput(Transform parent, string name, string value, float x, float y, float w, float h, int fontSize,
        bool multiline, Action<string> onChanged, Action<string> onEndEdit, int charLimit = -1)
    {
        var go = PanelAtTL(parent, name, EdInputBg, x, y, w, h);
        var edge = go.AddComponent<Outline>();
        edge.effectColor = Brown; edge.effectDistance = new Vector2(1.5f, -1.5f); edge.useGraphicAlpha = true;
        var textGo = new GameObject("Text", typeof(RectTransform));
        textGo.transform.SetParent(go.transform, false);
        var tt = textGo.AddComponent<Text>();
        tt.font = font; tt.fontSize = fontSize; tt.color = Ink;
        tt.alignment = multiline ? TextAnchor.UpperLeft : TextAnchor.MiddleLeft;
        tt.fontStyle = FontStyle.Normal;
        tt.supportRichText = false;
        tt.horizontalOverflow = multiline ? HorizontalWrapMode.Wrap : HorizontalWrapMode.Overflow;
        tt.verticalOverflow = VerticalWrapMode.Truncate;
        tt.raycastTarget = false;
        tt.lineSpacing = 1.08f;
        var trt = (RectTransform)textGo.transform;
        trt.anchorMin = Vector2.zero; trt.anchorMax = Vector2.one;
        float padV = multiline ? 5f : 2f;
        trt.offsetMin = new Vector2(7f, padV);
        trt.offsetMax = new Vector2(-7f, -padV);
        var field = go.AddComponent<InputField>();
        field.textComponent = tt;
        field.targetGraphic = go.GetComponent<Image>();
        field.lineType = multiline ? InputField.LineType.MultiLineNewline : InputField.LineType.SingleLine;
        field.transition = Selectable.Transition.None;
        var nav = new Navigation();
        nav.mode = Navigation.Mode.None;
        field.navigation = nav;
        field.caretWidth = 2;
        field.customCaretColor = true;
        field.caretColor = Ink;
        field.selectionColor = new Color(0.85f, 0.62f, 0.18f, 0.45f);
        field.characterLimit = charLimit > 0 ? charLimit : (multiline ? 240 : 24);
        field.text = value ?? "";
        if (onChanged != null) field.onValueChanged.AddListener(v => onChanged(v));
        if (onEndEdit != null) field.onEndEdit.AddListener(v => onEndEdit(v));
        eInputs[name] = field;
        var captured = field;
        EHitAdd((RectTransform)go.transform, () => FocusField(captured));
        return field;
    }

    private ESlider ESliderAdd(Transform parent, string key, float hitX, float hitY, float trackW, float min, float max, float step,
        bool isInt, bool enabled, Action<float> set, string fmt, Text valueText)
    {
        var hitGo = PanelAtTL(parent, "sl_" + key, new Color(1f, 1f, 1f, 0f), hitX, hitY, trackW + 12f, 26f);
        var track = PanelAtTL(hitGo.transform, "track", enabled ? TrackGrey : new Color(0.90f, 0.88f, 0.84f, 1f), 6f, 9f, trackW, 8f);
        var fillGo = PanelAtTL(track.transform, "fill", enabled ? GoldActive : new Color(0.74f, 0.70f, 0.64f, 1f), 0f, 0f, 0f, 8f);
        var knobGo = PanelAtTL(hitGo.transform, "knob", enabled ? Brown : new Color(0.68f, 0.63f, 0.57f, 1f), 6f, 5f, 6f, 16f);
        var s = new ESlider();
        s.key = key;
        s.rt = (RectTransform)hitGo.transform;
        s.trackLeft = 6f;
        s.trackW = trackW;
        s.min = min; s.max = max; s.step = step;
        s.isInt = isInt; s.enabled = enabled;
        s.fillRt = (RectTransform)fillGo.transform;
        s.knobRt = (RectTransform)knobGo.transform;
        s.valueText = valueText;
        s.fmt = fmt;
        s.set = set;
        eSliders.Add(s);
        return s;
    }

    private void SetSliderVisual(ESlider s, float v)
    {
        float frac = s.max > s.min ? Mathf.Clamp01((v - s.min) / (s.max - s.min)) : 0f;
        if (s.fillRt != null) s.fillRt.sizeDelta = new Vector2(s.trackW * frac, 8f);
        if (s.knobRt != null) s.knobRt.anchoredPosition = new Vector2(s.trackLeft + s.trackW * frac - 3f, -5f);
        if (s.valueText != null)
            s.valueText.text = s.fmt != null ? v.ToString(s.fmt, CultureInfo.InvariantCulture)
                : (s.isInt ? Mathf.RoundToInt(v).ToString(CultureInfo.InvariantCulture) : v.ToString("0.00", CultureInfo.InvariantCulture));
    }

    private void ApplySlider(ESlider s, float raw)
    {
        if (s == null || !s.enabled) return;
        float v = Mathf.Clamp(raw, s.min, s.max);
        if (s.isInt) v = Mathf.Round(v);
        else if (s.step > 0f) v = s.min + Mathf.Round((v - s.min) / s.step) * s.step;
        v = Mathf.Clamp(v, s.min, s.max);
        if (s.set != null) s.set(v);
        SetSliderVisual(s, v);
    }

    private void ERowSlider(Transform parent, float rowX, float y, float labelW, string label, string key, float min, float max,
        float step, bool isInt, float value, bool enabled, Action<float> set, string fmt)
    {
        var lbl = TextAtTL(parent, "lbl_" + key, label, 14, enabled ? Ink : MutedInk, TextAnchor.MiddleLeft, rowX, y, labelW, 26f);
        lbl.horizontalOverflow = HorizontalWrapMode.Overflow;
        float trackW = 112f;
        float vx = rowX + labelW + trackW + 14f;
        var vt = TextAtTL(parent, "val_" + key, "", 14, enabled ? Ink : MutedInk, TextAnchor.MiddleRight, vx, y, 60f, 26f);
        vt.horizontalOverflow = HorizontalWrapMode.Overflow;
        var s = ESliderAdd(parent, key, rowX + labelW, y, trackW, min, max, step, isInt, enabled, set, fmt, vt);
        SetSliderVisual(s, value);
    }

    private void ERowCred(Transform parent, float rowX, float y, float labelW, string label, string key, float trackW,
        bool has, float value, float defaultVal, Action<bool> setHas, Action<float> setVal)
    {
        var lbl = TextAtTL(parent, "lbl_" + key, label, 14, Ink, TextAnchor.MiddleLeft, rowX, y, labelW, 26f);
        lbl.horizontalOverflow = HorizontalWrapMode.Overflow;
        float vx = rowX + labelW + trackW + 14f;
        var vt = TextAtTL(parent, "val_" + key, "", 14, has ? Ink : MutedInk, TextAnchor.MiddleRight, vx, y, 38f, 26f);
        vt.horizontalOverflow = HorizontalWrapMode.Overflow;
        var s = ESliderAdd(parent, key, rowX + labelW, y, trackW, 0f, 1f, 0.01f, false, has, setVal, "0.00", vt);
        SetSliderVisual(s, has ? value : defaultVal);
        MakeChip(parent, key + "_def", has ? "自定义" : "默认", vx + 42f, y + 1f, 52f, 24f, () =>
        {
            if (has) setHas(false);
            else { setVal(defaultVal); setHas(true); }
            editorPending = Time.realtimeSinceStartup;
        }, 13);
        SetChipActive(key + "_def", !has);
    }

    // ---- editor rebuild -------------------------------------------------------------------

    private void RebuildEditor()
    {
        if (editRoot == null) return;
        if (!editorRebuilding) CommitFocusedField();
        editorRebuilding = true;
        editorPending = 0f;
        dragSlider = null;
        editorDragging = false;
        eHits.Clear();
        eSliders.Clear();
        eChipImgs.Clear();
        eChipTexts.Clear();
        eInputs.Clear();
        eSummaryText = null; eRunText = null; eRunImg = null; eOutIdText = null; eTotalText = null; eCmpNoteText = null;
        var t = editRoot.transform;
        for (int i = t.childCount - 1; i >= 0; i--) Destroy(t.GetChild(i).gameObject);
        if (editorCfg == null) LoadEditorForCurrent();
        if (editorCfg == null)
        {
            TextAtTL(t, "E_noCfg", "当前场景没有可编辑的配置——请切到内置的场景之一（如「8轮·约半数扩散」）", 18, MutedInk, TextAnchor.MiddleCenter, 105f, 480f, 1710f, 40f);
            editorRebuilding = false;
            RefreshEditorBadge();
            return;
        }
        var cfg = editorCfg;
        if (cfg.rounds < 1) cfg.rounds = 1;
        if (cfg.mediaRepetition > cfg.rounds) cfg.mediaRepetition = cfg.rounds;
        if (cfg.mediaRepetition < 1) cfg.mediaRepetition = 1;
        if (cfg.multiSourceRounds > cfg.rounds) cfg.multiSourceRounds = cfg.rounds;
        if (cfg.multiSourceRounds < 0) cfg.multiSourceRounds = 0;
        var ids = cfg.AgentIds();
        foreach (var iv in cfg.ivs)
        {
            iv.round = Mathf.Clamp(iv.round, 1, cfg.rounds);
            if (iv.action == "publish" && iv.via == "agent")
            {
                if (string.IsNullOrEmpty(iv.sender) || !ids.Contains(iv.sender)) iv.sender = ids.Count > 0 ? ids[0] : iv.sender;
                for (int k = iv.recipients.Count - 1; k >= 0; k--)
                    if (!ids.Contains(iv.recipients[k])) iv.recipients.RemoveAt(k);
            }
        }
        bool selOk = false;
        foreach (var iv in cfg.ivs) if (iv.id == editorSelIvId) { selOk = true; break; }
        if (!selOk) editorSelIvId = cfg.ivs.Count > 0 ? cfg.ivs[0].id : "";
        BuildParamsPanel(t);
        BuildTimetablePanel(t);
        BuildComparePanel(t);
        editorRebuilding = false;
        RefreshEditSummary();
    }

    private void RefreshEditSummary()
    {
        if (editorCfg == null) return;
        if (eSummaryText != null)
        {
            var d = EdDiff(editorCfg, editorBase);
            if (d.Count == 0)
                eSummaryText.text = "与原配置一致。\n改上方参数或在中间添加干预后，点下方「运行此配置」；运行在后台执行，完成后自动填入右侧对比 B。";
            else
            {
                int show = Mathf.Min(d.Count, 6);
                var sb = new StringBuilder();
                for (int i = 0; i < show; i++) { if (i > 0) sb.Append('\n'); sb.Append("· ").Append(d[i]); }
                if (d.Count > show) sb.Append("\n… 共 ").Append(d.Count).Append(" 处改动");
                eSummaryText.text = sb.ToString();
            }
        }
        if (eOutIdText != null)
            eOutIdText.text = "完成后生成新场景「" + EditorShort() + " · 种子 " + editorCfg.seed.ToString(CultureInfo.InvariantCulture) + "」，出现在页签末尾";
        if (eTotalText != null)
        {
            int tot = editorCfg.TotalAgents();
            eTotalText.text = "总人数 " + tot + " / 200" + (tot > 200 ? "（超限：运行会报错）" : "");
            eTotalText.color = tot > 200 ? EdWarn : MutedInk;
        }
        RefreshEditorBadge();
    }

    private void RefreshEditorBadge()
    {
        if (statusBadgeText == null || !editMode) return;
        if (sandboxProc != null && sandboxFromEditor)
        {
            statusBadgeText.text = "编辑 · " + sandboxJobLabel + " · 运行中";
            UpdateRunBtn();
            return;
        }
        var d = EdDiff(editorCfg, editorBase);
        string s = "编辑 · " + (d.Count == 0 ? "未修改" : d.Count + " 处改动");
        if (!string.IsNullOrEmpty(lastEditorResultId) && cmpBId == lastEditorResultId)
            s += " · 上次结果已入对比 B";
        statusBadgeText.text = s;
        UpdateRunBtn();
    }

    private void UpdateRunBtn()
    {
        if (eRunImg == null || eRunText == null) return;
        bool running = sandboxProc != null;
        bool mine = running && sandboxFromEditor;
        if (mine)
        {
            eRunText.text = "运行中… 完成后自动填入右侧对比 B";
            eRunImg.color = GoldActive;
        }
        else if (running)
        {
            eRunText.text = "沙盒忙：请等当前任务结束";
            eRunImg.color = TrackGrey;
        }
        else
        {
            eRunText.text = "运行此配置（约 3 分钟 · 后台执行 · 完成后自动进入对比 B）";
            eRunImg.color = GoldActive;
        }
        eRunText.color = Color.white;
    }

    // ---- editor run -----------------------------------------------------------------------

    private void StartEditorRun()
    {
        if (sandboxProc != null) { ShowSandboxBanner(0, "沙盒运行中：" + sandboxJobLabel + " · 请等当前任务结束", 3f); return; }
        if (string.IsNullOrEmpty(sandboxRepo)) { ShowSandboxBanner(2, "未找到引擎目录（scripts/sandbox_runner.py）——运行需在仓库的 unity_viewer/Build 中启动", 12f); return; }
        if (editorCfg == null) return;
        CommitFocusedField();
        string jobCfgRel = "runs/sandbox/jobs/player_edit.json";
        string jobCfg = Path.Combine(sandboxRepo, "runs", "sandbox", "jobs", "player_edit.json");
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(jobCfg));
            File.WriteAllText(jobCfg, editorCfg.ToJson(), new UTF8Encoding(false));
        }
        catch (Exception exc)
        {
            ShowSandboxBanner(2, "无法写入草稿配置：" + exc.Message, 12f);
            return;
        }
        StartSandboxProcess("编辑 · " + EditorShort() + " · 种子 " + editorCfg.seed.ToString(CultureInfo.InvariantCulture), jobCfgRel, "", true);
    }

    // ---- params panel ---------------------------------------------------------------------

    private void BuildParamsPanel(Transform root)
    {
        var cfg = editorCfg;
        var panel = ECard(root, "EditParams", Parchment, 105f, 204f, 672f, 800f);
        var pt = panel.transform;
        TextAtTL(pt, "Title", "参数 · " + EditorShort(), 19, Ink, TextAnchor.MiddleLeft, 14f, 8f, 360f, 26f);
        TextAtTL(pt, "Sub", "与原配置相比的改动只进草稿", 12, MutedInk, TextAnchor.MiddleRight, 330f, 12f, 328f, 20f);

        float c1 = 12f, c2 = 340f, lw = 114f;

        // --- col 1 ---
        var slSeed = TextAtTL(pt, "lbl_seed", "随机种子", 14, Ink, TextAnchor.MiddleLeft, c1, 44f, lw, 26f);
        slSeed.horizontalOverflow = HorizontalWrapMode.Overflow;
        EInput(pt, "E_seed", cfg.seed.ToString(CultureInfo.InvariantCulture), c1 + lw, 44f, 92f, 26f, 14, false, null, v =>
        {
            int n;
            if (int.TryParse(v.Trim(), NumberStyles.Integer, CultureInfo.InvariantCulture, out n))
            {
                n = Mathf.Clamp(n, 0, 999999);
                if (n != cfg.seed) cfg.seed = n;
            }
            editorPending = Time.realtimeSinceStartup;
        });
        MakeChip(pt, "E_seedRand", "随机", c1 + lw + 98f, 44f, 60f, 26f, () =>
        {
            cfg.seed = UnityEngine.Random.Range(0, 1000000);
            editorPending = Time.realtimeSinceStartup;
        }, 13);

        ERowSlider(pt, c1, 80f, lw, "总轮数", "rounds", 1f, 60f, 1f, true, cfg.rounds, true, v =>
        {
            int r = Mathf.RoundToInt(v);
            cfg.rounds = r;
            if (cfg.mediaRepetition > r) cfg.mediaRepetition = r;
            if (cfg.multiSourceRounds > r) cfg.multiSourceRounds = r;
            foreach (var iv in cfg.ivs) if (iv.round > r) iv.round = r;
        }, null);
        ERowSlider(pt, c1, 114f, lw, "公开发声率", "base_public_rate", 0f, 1f, 0.01f, false, cfg.basePublicRate, true, v => cfg.basePublicRate = v, "0.00");
        ERowSlider(pt, c1, 148f, lw, "同伴压力", "peer_pressure", 0f, 1f, 0.01f, false, cfg.peerPressure, true, v => cfg.peerPressure = v, "0.00");
        ERowSlider(pt, c1, 182f, lw, "微观·宏观耦合", "micro_macro_coupling", 0f, 1f, 0.01f, false, cfg.microMacroCoupling, true, v => cfg.microMacroCoupling = v, "0.00");
        ERowSlider(pt, c1, 216f, lw, "选择性接触", "selective_exposure", 0f, 1f, 0.01f, false, cfg.selectiveExposure, true, v => cfg.selectiveExposure = v, "0.00");

        var slSg = TextAtTL(pt, "lbl_seedGroup", "种子组", 14, Ink, TextAnchor.MiddleLeft, c1, 258f, lw, 26f);
        slSg.horizontalOverflow = HorizontalWrapMode.Overflow;
        string[] sgs = { "none", "A", "B", "C", "D", "E" };
        for (int k = 0; k < sgs.Length; k++)
        {
            string g = sgs[k];
            bool act = g == "none" ? cfg.seedGroup == null : cfg.seedGroup == g;
            MakeChip(pt, "E_seed_g_" + g, g == "none" ? "无" : g, c1 + lw + k * 33f, 258f, 30f, 26f, () =>
            {
                if (g == "none") { cfg.seedGroup = null; cfg.seedCount = 0; cfg.hasSeedBelief = false; }
                else
                {
                    int gi = Array.IndexOf(GroupIds, g);
                    cfg.seedGroup = g;
                    if (cfg.seedCount <= 0 || cfg.seedCount > cfg.counts[gi]) cfg.seedCount = cfg.counts[gi];
                    if (!cfg.hasSeedBelief) { cfg.hasSeedBelief = true; cfg.seedBelief = 0.85f; }
                }
                editorPending = Time.realtimeSinceStartup;
            }, 13);
            if (act) SetChipActive("E_seed_g_" + g, true);
        }
        int sgIdx = cfg.seedGroup != null ? Array.IndexOf(GroupIds, cfg.seedGroup) : -1;
        float seedMax = sgIdx >= 0 ? Mathf.Max(1, cfg.counts[sgIdx]) : 1f;
        float seedVal = sgIdx >= 0 ? Mathf.Clamp(cfg.seedCount, 1, (int)seedMax) : 1f;
        ERowSlider(pt, c1, 294f, lw, "种子人数", "seed_count", 1f, seedMax, 1f, true, seedVal, sgIdx >= 0, v => cfg.seedCount = Mathf.RoundToInt(v), null);
        ERowSlider(pt, c1, 328f, lw, "种子信念", "seed_belief", 0f, 1f, 0.01f, false, cfg.hasSeedBelief ? cfg.seedBelief : 0.85f, sgIdx >= 0 && cfg.hasSeedBelief, v => cfg.seedBelief = v, "0.00");

        // --- col 2 ---
        ERowSlider(pt, c2, 44f, lw, KnobLabel("media_repetition", "首发报道重复轮数"), "media_rep", 1f, cfg.rounds, 1f, true, cfg.mediaRepetition, true, v => cfg.mediaRepetition = Mathf.RoundToInt(v), null);
        ERowCred(pt, c2, 80f, 110f, KnobLabel("story_credibility", "首发报道可信度"), "story_cred", 80f, cfg.hasStoryCred, cfg.storyCred, 0.55f, h => cfg.hasStoryCred = h, v => cfg.storyCred = v);
        ERowSlider(pt, c2, 116f, lw, KnobLabel("multi_source_rounds", "多来源交替轮数"), "ms_rounds", 0f, cfg.rounds, 1f, true, cfg.multiSourceRounds, true, v => cfg.multiSourceRounds = Mathf.RoundToInt(v), null);
        ERowCred(pt, c2, 152f, 110f, KnobLabel("multi_source_credibility", "第二来源可信度"), "ms_cred", 80f, cfg.hasMultiSourceCred, cfg.multiSourceCred, 0.90f, h => cfg.hasMultiSourceCred = h, v => cfg.multiSourceCred = v);

        var gh = TextAtTL(pt, "GrpHead", "人群构成 · 人数 / 初始信念（每组 1–60 · 总人数 ≤ 200）", 13, MutedInk, TextAnchor.MiddleLeft, c2, 192f, 318f, 20f);
        gh.horizontalOverflow = HorizontalWrapMode.Overflow;
        for (int i = 0; i < 5; i++)
        {
            int gi = i;
            string gid = GroupIds[i];
            float gy = 218f + i * 50f;
            PanelAtTL(pt, "EdSw" + gid, GroupColors[i], c2, gy + 4f, 8f, 18f);
            var gl = TextAtTL(pt, "EdGl" + gid, gid + " " + GroupLabels[i], 14, Ink, TextAnchor.MiddleLeft, c2 + 12f, gy, 84f, 26f);
            gl.horizontalOverflow = HorizontalWrapMode.Overflow;
            MakeChip(pt, "E_cntMinus_" + gid, "−", c2 + 96f, gy, 24f, 26f, () =>
            {
                if (cfg.counts[gi] > 1) { cfg.counts[gi]--; editorPending = Time.realtimeSinceStartup; }
            }, 15);
            EInput(pt, "E_cnt_" + gid, cfg.counts[i].ToString(CultureInfo.InvariantCulture), c2 + 122f, gy, 40f, 26f, 14, false, null, v =>
            {
                int n;
                if (int.TryParse(v.Trim(), NumberStyles.Integer, CultureInfo.InvariantCulture, out n))
                {
                    n = Mathf.Clamp(n, 1, 60);
                    if (n != cfg.counts[gi]) cfg.counts[gi] = n;
                }
                editorPending = Time.realtimeSinceStartup;
            });
            MakeChip(pt, "E_cntPlus_" + gid, "+", c2 + 164f, gy, 24f, 26f, () =>
            {
                if (cfg.counts[gi] < 60) { cfg.counts[gi]++; editorPending = Time.realtimeSinceStartup; }
            }, 15);
            var vt = TextAtTL(pt, "val_gb_" + gid, "", 14, Ink, TextAnchor.MiddleRight, c2 + 276f, gy, 40f, 26f);
            vt.horizontalOverflow = HorizontalWrapMode.Overflow;
            var s = ESliderAdd(pt, "gb_" + gid, c2 + 190f, gy, 74f, 0f, 1f, 0.01f, false, true, v => cfg.beliefs[gi] = v, "0.00", vt);
            SetSliderVisual(s, cfg.beliefs[i]);
        }
        eTotalText = TextAtTL(pt, "Total", "", 13, MutedInk, TextAnchor.MiddleLeft, c2, 472f, 318f, 20f);
        var gnote = TextAtTL(pt, "GrpNote", "改人数会重新编排组内成员；个体消息的发送者 / 收件人会自动校正。", 12, MutedInk, TextAnchor.UpperLeft, c2, 494f, 318f, 30f);
        gnote.lineSpacing = 1.0f;

        // --- summary + actions ---
        var sbox = PanelAtTL(pt, "SummaryBox", TileBg, 12f, 526f, 648f, 148f);
        TextAtTL(sbox.transform, "SumTitle", "与原配置相比的改动（运行前预览）", 13, Ink, TextAnchor.MiddleLeft, 10f, 5f, 400f, 20f);
        eSummaryText = TextAtTL(sbox.transform, "SumText", "", 13, EdInkSoft, TextAnchor.UpperLeft, 10f, 28f, 628f, 114f);
        eSummaryText.verticalOverflow = VerticalWrapMode.Truncate;
        eSummaryText.lineSpacing = 1.05f;
        eOutIdText = TextAtTL(pt, "OutId", "", 13, MutedInk, TextAnchor.MiddleLeft, 14f, 678f, 644f, 22f);
        eOutIdText.horizontalOverflow = HorizontalWrapMode.Overflow;
        MakeChip(pt, "E_reset", "恢复原配置", 14f, 704f, 120f, 44f, () =>
        {
            if (editorBase == null) return;
            editorCfg = editorBase.Clone();
            editorSelIvId = "";
            editorPending = Time.realtimeSinceStartup;
        }, 15);
        eRunImg = MakeChip(pt, "E_run", "运行此配置（约 3 分钟 · 后台执行 · 完成后自动进入对比 B）", 142f, 704f, 514f, 44f, () => StartEditorRun(), 15);
        eRunText = eChipTexts["E_run"];
        var foot = TextAtTL(pt, "EdFoot", "「运行此配置」会在后台用当前草稿重算一遍（约 3 分钟，期间可以切页签或回放等待）；完成后新场景进入页签末尾，并自动填进右侧对比 B。", 12, MutedInk, TextAnchor.UpperLeft, 14f, 754f, 644f, 40f);
        foot.lineSpacing = 1.0f;
    }

    // ---- timetable panel ------------------------------------------------------------------

    private List<int> SortedIvIndices(EditConfig cfg)
    {
        var order = new List<int>();
        for (int i = 0; i < cfg.ivs.Count; i++) order.Add(i);
        order.Sort((x, y) =>
        {
            int c = cfg.ivs[x].round.CompareTo(cfg.ivs[y].round);
            return c != 0 ? c : x.CompareTo(y);
        });
        return order;
    }

    private string NextIvId()
    {
        int max = 0;
        foreach (var iv in editorCfg.ivs)
        {
            if (iv.id != null && iv.id.StartsWith("iv", StringComparison.Ordinal))
            {
                int n;
                if (int.TryParse(iv.id.Substring(2), NumberStyles.Integer, CultureInfo.InvariantCulture, out n) && n > max) max = n;
            }
        }
        int next = max + 1;
        while (true)
        {
            string id = "iv" + next.ToString("00", CultureInfo.InvariantCulture);
            bool used = false;
            foreach (var iv in editorCfg.ivs) if (iv.id == id) { used = true; break; }
            if (!used) return id;
            next++;
        }
    }

    private EditIv NewIv(string kind)
    {
        var iv = new EditIv();
        iv.id = NextIvId();
        iv.round = 1;
        if (kind == "retract")
        {
            iv.action = "retract";
            iv.target = DefaultStreamTarget(ActiveMeta());
        }
        else if (kind == "agent")
        {
            iv.action = "publish";
            iv.via = "agent";
            iv.kind = "comment";
            iv.visibility = "public";
            var ids = editorCfg.AgentIds();
            iv.sender = ids.Count > 0 ? ids[0] : "A-1";
            iv.text = "";
            iv.stance = 0f;
            iv.sdqc = "";
        }
        else
        {
            iv.action = "publish";
            iv.via = "media";
            var meta = ActiveMeta();
            iv.outletId = DefaultOutletId(meta);
            iv.kind = "media";
            iv.text = "";
            iv.stance = 0f;
            iv.sdqc = "";
            iv.hasCred = false;
            var dflt = FindOutlet(MetaOutlets(meta), iv.outletId);
            iv.cred = dflt != null ? dflt.credibility : 0.55f;
        }
        return iv;
    }

    private void BuildTimetablePanel(Transform root)
    {
        var cfg = editorCfg;
        var panel = ECard(root, "EditTimetable", Parchment, 790f, 204f, 560f, 800f);
        var pt = panel.transform;
        TextAtTL(pt, "Title", "消息时间表 · 干预", 19, Ink, TextAnchor.MiddleLeft, 14f, 8f, 300f, 26f);
        TextAtTL(pt, "Sub", "共 " + cfg.ivs.Count + " 条 · 到轮次执行 · 点卡片编辑", 12, MutedInk, TextAnchor.MiddleRight, 214f, 12f, 332f, 20f);
        MakeChip(pt, "E_addMedia", "+ 发布 · 媒体", 14f, 44f, 164f, 30f, () =>
        {
            var iv = NewIv("media"); cfg.ivs.Add(iv); editorSelIvId = iv.id; editorPending = Time.realtimeSinceStartup;
        });
        MakeChip(pt, "E_addAgent", "+ 发布 · 个体", 184f, 44f, 164f, 30f, () =>
        {
            var iv = NewIv("agent"); cfg.ivs.Add(iv); editorSelIvId = iv.id; editorPending = Time.realtimeSinceStartup;
        });
        MakeChip(pt, "E_addRetract", "+ 撤回", 354f, 44f, 164f, 30f, () =>
        {
            var iv = NewIv("retract"); cfg.ivs.Add(iv); editorSelIvId = iv.id; editorPending = Time.realtimeSinceStartup;
        });

        var order = SortedIvIndices(cfg);
        if (order.Count == 0)
        {
            var em = TextAtTL(pt, "Empty", "还没有干预。\n用上方按钮在指定轮次发布消息（媒体 / 个体）或撤回数据流 / 场景事件。\n每条干预在所选轮次开始时执行，效果可在右侧「结果对比」查看。", 13, MutedInk, TextAnchor.UpperLeft, 16f, 92f, 528f, 74f);
            em.lineSpacing = 1.12f;
        }
        int shown = Mathf.Min(3, order.Count);
        for (int k = 0; k < shown; k++)
        {
            var iv = cfg.ivs[order[k]];
            float y = 86f + k * 58f;
            bool sel = iv.id == editorSelIvId;
            var card = PanelAtTL(pt, "card_" + iv.id, sel ? CellSelected : RowPaper, 14f, y, 532f, 52f);
            var ce = card.AddComponent<Outline>();
            ce.effectColor = Brown; ce.effectDistance = new Vector2(1.5f, -1.5f); ce.useGraphicAlpha = true;
            ce.enabled = sel;
            string idCopy = iv.id;
            EHitAdd((RectTransform)card.transform, () => { editorSelIvId = idCopy; editorPending = Time.realtimeSinceStartup; });
            var t1 = TextAtTL(card.transform, "l1", IvHead(iv), 14, Ink, TextAnchor.MiddleLeft, 10f, 3f, 470f, 22f);
            t1.horizontalOverflow = HorizontalWrapMode.Overflow;
            var t2 = TextAtTL(card.transform, "l2", IvPreview(iv), 12, MutedInk, TextAnchor.MiddleLeft, 10f, 26f, 470f, 20f);
            t2.horizontalOverflow = HorizontalWrapMode.Overflow;
            MakeChip(card.transform, "E_del_" + iv.id, "×", 494f, 11f, 30f, 30f, () =>
            {
                cfg.ivs.Remove(iv);
                if (editorSelIvId == iv.id) editorSelIvId = "";
                editorPending = Time.realtimeSinceStartup;
            }, 15);
        }
        if (order.Count > 3)
            TextAtTL(pt, "More", "… 共 " + order.Count + " 条，列表按轮次排序仅显示前 3 条（删除或调整轮次后可见后面的）", 12, MutedInk, TextAnchor.MiddleLeft, 16f, 258f, 528f, 18f);

        var d = PanelAtTL(pt, "IvDetail", TileBg, 14f, 268f, 532f, 518f);
        EditIv cur = null;
        foreach (var iv in cfg.ivs) if (iv.id == editorSelIvId) { cur = iv; break; }
        if (cur == null)
        {
            var outs0 = MetaOutlets(ActiveMeta());
            string outNames = "";
            for (int k = 0; k < outs0.Length; k++)
            {
                if (outs0[k] == null) continue;
                if (outNames.Length > 0) outNames += " / ";
                outNames += outs0[k].label;
            }
            var hint = TextAtTL(d.transform, "NoSel", "选中上方一条干预卡片，在这里编辑它的轮次、出口、正文等。\n\n三类干预：\n· 发布 · 媒体 —— 在指定轮次由某个出口（" + outNames + "）发一条消息；\n· 发布 · 个体 —— 由某个人物公开发，或私下发给指定的几个人；\n· 撤回 —— 从指定轮次起停掉一条内置数据流、一个场景事件，或本配置里的某条发布。", 13, MutedInk, TextAnchor.UpperLeft, 14f, 10f, 504f, 300f);
            hint.lineSpacing = 1.15f;
            return;
        }
        BuildIvDetail(d.transform, cur);
    }

    private void BuildIvDetail(Transform d, EditIv iv)
    {
        var cfg = editorCfg;
        TextAtTL(d, "h", iv.Title() + " · 第 " + iv.round + " 轮", 16, Ink, TextAnchor.MiddleLeft, 12f, 6f, 360f, 26f);
        MakeChip(d, "E_delIv", "删除此条", 430f, 6f, 90f, 26f, () =>
        {
            cfg.ivs.Remove(iv);
            editorSelIvId = "";
            editorPending = Time.realtimeSinceStartup;
        }, 13);
        ERowSlider(d, 12f, 38f, 92f, "执行轮次", "iv_round", 1f, cfg.rounds, 1f, true, Mathf.Clamp(iv.round, 1, cfg.rounds), true, v => iv.round = Mathf.RoundToInt(v), null);
        if (iv.action == "retract") BuildRetractDetail(d, iv);
        else if (iv.via == "agent") BuildAgentDetail(d, iv);
        else BuildMediaDetail(d, iv);
    }

    private string[] SdqcLabels = { "", "Support", "Deny", "Query", "Comment" };

    private void BuildSdqcRow(Transform d, EditIv iv, float labelX, float chipX, float y, float chipW)
    {
        var lb = TextAtTL(d, "lbl_sdqc", "消息类型", 13, Ink, TextAnchor.MiddleLeft, labelX, y + 2f, 64f, 22f);
        lb.horizontalOverflow = HorizontalWrapMode.Overflow;
        for (int k = 0; k < SdqcLabels.Length; k++)
        {
            string v = SdqcLabels[k];
            string name = "E_sdqc_" + (v == "" ? "none" : v);
            ChipEx(d, name, v == "" ? "无" : SdqcLabel(v), chipX + k * (chipW + 4f), y, chipW, 26f, () =>
            {
                iv.sdqc = v;
                editorPending = Time.realtimeSinceStartup;
            }, 12, iv.sdqc == v, GoldActive, Parchment, Color.white, Ink);
        }
    }

    private void BuildMediaDetail(Transform d, EditIv iv)
    {
        var outlets = MetaOutlets(ActiveMeta());
        TextAtTL(d, "OutL", "发布出口（可信度和触达决定谁能看到）", 13, Ink, TextAnchor.MiddleLeft, 12f, 72f, 420f, 20f);
        for (int k = 0; k < outlets.Length; k++)
        {
            var o = outlets[k];
            if (o == null) continue;
            string oid = o.id;
            string otext = string.IsNullOrEmpty(o.label) ? oid : o.label;
            ChipEx(d, "E_outlet_" + oid, otext, 12f + k * 172f, 94f, 168f, 28f, () =>
            {
                iv.outletId = oid;
                editorPending = Time.realtimeSinceStartup;
            }, FitChipFont(otext, 168f, 13, 10), iv.outletId == oid, GoldActive, Parchment, Color.white, Ink);
        }
        BuildSdqcRow(d, iv, 12f, 78f, 130f, 86f);
        ERowSlider(d, 12f, 162f, 110f, "立场", "iv_stance", 0f, 1f, 0.01f, false, iv.stance, true, v => iv.stance = v, "0.00");
        TextAtTL(d, "StanceNote", "0 = 辟谣倾向 · 1 = 传谣倾向", 12, MutedInk, TextAnchor.MiddleLeft, 12f, 190f, 320f, 18f);
        ERowCred(d, 12f, 212f, 110f, "可信度", "iv_cred", 80f, iv.hasCred, iv.cred, 0.55f, h => iv.hasCred = h, v => iv.cred = v);
        TextAtTL(d, "TextL", "正文（必填）", 13, Ink, TextAnchor.MiddleLeft, 12f, 246f, 220f, 20f);
        var curOut = FindOutlet(outlets, iv.outletId);
        string info = curOut != null
            ? curOut.label + " · 默认可信度 " + TrimZero(curOut.credibility) + " · 触达 " + TrimZero(curOut.reach)
            : OutletLabel(iv.outletId);
        var inf = TextAtTL(d, "OutletInfo", info, 12, MutedInk, TextAnchor.MiddleRight, 260f, 248f, 260f, 18f);
        inf.horizontalOverflow = HorizontalWrapMode.Overflow;
        EInput(d, "E_ivText", iv.text, 12f, 268f, 508f, 114f, 14, true, v => iv.text = v, null);
        var noteSb = new StringBuilder("出口默认（可信度 / 触达）：");
        for (int k = 0; k < outlets.Length; k++)
        {
            if (outlets[k] == null) continue;
            if (k > 0) noteSb.Append(" · ");
            noteSb.Append(outlets[k].label).Append(' ').Append(TrimZero(outlets[k].credibility)).Append(" / ").Append(TrimZero(outlets[k].reach));
        }
        noteSb.Append("。可信度选「默认」就按出口默认算；触达决定这条消息能送到多少人。");
        var notes = TextAtTL(d, "OutNote", noteSb.ToString(), 12, MutedInk, TextAnchor.UpperLeft, 12f, 392f, 508f, 34f);
        notes.lineSpacing = 1.0f;
        var eng = TextAtTL(d, "EngNote", "这条消息在指定轮次由出口按触达范围投递给个体；消息类型只是给下游的标签（支持 / 否认 / 求证 / 评论 或无）。", 12, MutedInk, TextAnchor.UpperLeft, 12f, 436f, 508f, 50f);
        eng.lineSpacing = 1.0f;
    }

    private void CycleSender(EditIv iv, int dir)
    {
        var ids = editorCfg.AgentIds();
        if (ids.Count == 0) return;
        int idx = ids.IndexOf(iv.sender);
        if (idx < 0) idx = 0;
        else idx = ((idx + dir) % ids.Count + ids.Count) % ids.Count;
        iv.sender = ids[idx];
        editorPending = Time.realtimeSinceStartup;
    }

    private void BuildAgentDetail(Transform d, EditIv iv)
    {
        var cfg = editorCfg;
        TextAtTL(d, "KindL", "类型", 13, Ink, TextAnchor.MiddleLeft, 12f, 74f, 64f, 24f);
        string[] kinds = { "comment", "debunk", "rumor" };
        string[] kindLabels = { "评论", "辟谣", "传闻" };
        for (int k = 0; k < kinds.Length; k++)
        {
            string kk = kinds[k];
            ChipEx(d, "E_kind_" + kk, kindLabels[k], 84f + k * 148f, 72f, 144f, 28f, () =>
            {
                iv.kind = kk;
                editorPending = Time.realtimeSinceStartup;
            }, 13, (string.IsNullOrEmpty(iv.kind) ? "comment" : iv.kind) == kk, GoldActive, Parchment, Color.white, Ink);
        }
        TextAtTL(d, "VisL", "可见", 13, Ink, TextAnchor.MiddleLeft, 12f, 108f, 64f, 24f);
        ChipEx(d, "E_vis_public", "公开", 84f, 106f, 120f, 28f, () =>
        {
            iv.visibility = "public";
            editorPending = Time.realtimeSinceStartup;
        }, 13, iv.visibility != "private", GoldActive, Parchment, Color.white, Ink);
        ChipEx(d, "E_vis_private", "私密", 208f, 106f, 120f, 28f, () =>
        {
            iv.visibility = "private";
            editorPending = Time.realtimeSinceStartup;
        }, 13, iv.visibility == "private", GoldActive, Parchment, Color.white, Ink);
        TextAtTL(d, "SenderL", "发送者", 13, Ink, TextAnchor.MiddleLeft, 340f, 108f, 50f, 24f);
        MakeChip(d, "E_senderPrev", "◀", 392f, 106f, 24f, 28f, () => CycleSender(iv, -1), 12);
        TextAtTL(d, "SenderName", PersonShort(iv.sender), 12, Ink, TextAnchor.MiddleCenter, 416f, 106f, 78f, 28f);
        MakeChip(d, "E_senderNext", "▶", 494f, 106f, 24f, 28f, () => CycleSender(iv, 1), 12);

        BuildSdqcRow(d, iv, 12f, 78f, 142f, 86f);
        ERowSlider(d, 12f, 178f, 110f, "立场", "iv_stance", 0f, 1f, 0.01f, false, iv.stance, true, v => iv.stance = v, "0.00");
        ERowCred(d, 12f, 212f, 110f, "可信度", "iv_cred", 80f, iv.hasCred, iv.cred, 0.5f, h => iv.hasCred = h, v => iv.cred = v);
        TextAtTL(d, "TextL", "正文（必填）", 13, Ink, TextAnchor.MiddleLeft, 12f, 244f, 300f, 20f);
        EInput(d, "E_ivText", iv.text, 12f, 266f, 508f, 80f, 14, true, v => iv.text = v, null);

        if (iv.visibility == "private")
        {
            var rl = TextAtTL(d, "RcptL", "收件人（必选 · 不能只发给自己）", 13, Ink, TextAnchor.MiddleLeft, 12f, 352f, 380f, 20f);
            rl.horizontalOverflow = HorizontalWrapMode.Overflow;
            var rn = TextAtTL(d, "RcptN", "已选 " + iv.recipients.Count + " 人", 12, MutedInk, TextAnchor.MiddleRight, 392f, 354f, 128f, 18f);
            rn.horizontalOverflow = HorizontalWrapMode.Overflow;
            for (int i = 0; i < 5; i++)
            {
                int gi = i;
                string gid = GroupIds[i];
                float gy = 374f + i * 24f;
                PanelAtTL(d, "Rsw" + i, GroupColors[i], 12f, gy + 4f, 6f, 14f);
                MakeChip(d, "E_rcptG_" + gid, gid + " 全选", 22f, gy + 1f, 62f, 20f, () =>
                {
                    int cnt = editorCfg.counts[gi];
                    bool all = cnt > 0;
                    for (int n = 1; n <= cnt; n++)
                        if (!iv.recipients.Contains(gid + "-" + n.ToString(CultureInfo.InvariantCulture))) { all = false; break; }
                    for (int n = 1; n <= cnt; n++)
                    {
                        string aid = gid + "-" + n.ToString(CultureInfo.InvariantCulture);
                        if (all) iv.recipients.Remove(aid);
                        else if (!iv.recipients.Contains(aid)) iv.recipients.Add(aid);
                    }
                    editorPending = Time.realtimeSinceStartup;
                }, 11);
                int n2 = Mathf.Max(1, cfg.counts[i]);
                float cellW = Mathf.Min(18f, (432f - (n2 - 1) * 2f) / n2);
                int fs = cellW >= 15f ? 10 : (cellW >= 10f ? 9 : 8);
                for (int n = 1; n <= cfg.counts[i]; n++)
                {
                    string aid = gid + "-" + n.ToString(CultureInfo.InvariantCulture);
                    float cx = 90f + (n - 1) * (cellW + 2f);
                    bool sel = iv.recipients.Contains(aid);
                    bool isSender = aid == iv.sender;
                    string label = cellW >= 9f ? n.ToString(CultureInfo.InvariantCulture) : "";
                    ChipEx(d, "E_rcpt_" + aid, label, cx, gy + 1f, cellW, 20f, () =>
                    {
                        if (iv.recipients.Contains(aid)) iv.recipients.Remove(aid);
                        else iv.recipients.Add(aid);
                        editorPending = Time.realtimeSinceStartup;
                    }, fs, sel, isSender ? Brown : GroupColors[gi], RowPaper, Color.white, isSender ? Color.white : MutedInk, 1f);
                }
            }
        }
        else
        {
            var pn = TextAtTL(d, "PubNote", "公开消息会投递给所有人（受选择性接触影响），无需选择收件人；切到「私密」可以指定收件人，只有列出的个体能收到。", 12, MutedInk, TextAnchor.UpperLeft, 12f, 354f, 508f, 36f);
            pn.lineSpacing = 1.0f;
        }
        float engY = iv.visibility == "private" ? 494f : 398f;
        var eng = TextAtTL(d, "EngNote", "公开和私密都在指定轮次发出；可信度选「默认」就按发送者默认处理。", 12, MutedInk, TextAnchor.UpperLeft, 12f, engY, 508f, 20f);
        eng.horizontalOverflow = HorizontalWrapMode.Overflow;
    }

    private void BuildRetractDetail(Transform d, EditIv iv)
    {
        var cfg = editorCfg;
        var meta = ActiveMeta();
        TextAtTL(d, "StreamL", "数据流（内置的重复发布流）", 13, Ink, TextAnchor.MiddleLeft, 12f, 72f, 420f, 20f);
        string[] streams = MetaStreamIds(meta);
        for (int k = 0; k < streams.Length; k++)
        {
            string t = streams[k];
            string slab = StreamLabel(t);
            ChipEx(d, "E_tgt_" + t, slab, 12f + k * 174f, 94f, 168f, 28f, () =>
            {
                iv.target = t;
                editorPending = Time.realtimeSinceStartup;
            }, FitChipFont(slab, 168f, 13, 10), iv.target == t, GoldActive, Parchment, Color.white, Ink);
        }
        string streamNote = null;
        if (meta != null && meta.streams != null && meta.streams.Length > 0)
        {
            var parts = new List<string>();
            foreach (var id in streams)
                foreach (var s in meta.streams)
                    if (s != null && s.id == id && !string.IsNullOrEmpty(s.note)) { parts.Add(s.note); break; }
            if (parts.Count > 0) streamNote = string.Join(" · ", parts.ToArray());
        }
        if (string.IsNullOrEmpty(streamNote))
            streamNote = "首发报道的重复发布 · 独立复核 · 交替多来源整条流";
        var sn = TextAtTL(d, "StreamN", streamNote, 12, MutedInk, TextAnchor.UpperLeft, 12f, 126f, 508f, 32f);
        sn.lineSpacing = 1.0f;
        TextAtTL(d, "EventL", "场景事件（选中的事件从该轮起不再发生）", 13, Ink, TextAnchor.MiddleLeft, 12f, 160f, 508f, 20f);
        var evIds = MetaEventIds(meta);
        int k2 = 0;
        for (int i = 0; i < evIds.Length; i++)
        {
            string t = evIds[i];
            if (Array.IndexOf(streams, t) >= 0) continue;
            int col = k2 % 3, row = k2 / 3;
            k2++;
            string elab = EventLabel(t);
            ChipEx(d, "E_tgt_" + t, elab, 12f + col * 174f, 182f + row * 30f, 168f, 26f, () =>
            {
                iv.target = t;
                editorPending = Time.realtimeSinceStartup;
            }, FitChipFont(elab, 168f, 12, 9), iv.target == t, GoldActive, Parchment, Color.white, Ink);
        }
        TextAtTL(d, "IvL", "本配置里添加的发布（撤回后该条发布不再生效）", 13, Ink, TextAnchor.MiddleLeft, 12f, 304f, 508f, 20f);
        int kp = 0;
        foreach (var pub in cfg.ivs)
        {
            if (pub.action != "publish" || kp >= 12) continue;
            string t = "iv:" + pub.id;
            int col = kp % 4, row = kp / 4;
            kp++;
            string plab = "第" + pub.round + "轮 " + pub.Title();
            ChipEx(d, "E_tgt_" + t, plab, 12f + col * 130f, 326f + row * 30f, 124f, 26f, () =>
            {
                iv.target = t;
                editorPending = Time.realtimeSinceStartup;
            }, FitChipFont(plab, 124f, 12, 9), iv.target == t, GoldActive, Parchment, Color.white, Ink);
        }
        var eng = TextAtTL(d, "EngNote", "撤回从指定轮次起生效：该数据流 / 事件在这一轮之前照常，此后停止。撤回一条发布时，如果它的发布轮次不早于撤回轮次，就整条跳过。", 12, MutedInk, TextAnchor.UpperLeft, 12f, 452f, 508f, 50f);
        eng.lineSpacing = 1.0f;
    }

    // ---- compare panel --------------------------------------------------------------------

    private class CmpStats
    {
        public string id, title, note;
        public float finalMean, peakMean;
        public int t50, disabledFinal, rounds;
        public float[] means;
        public readonly float[] groupFinal = new float[5];
        public readonly bool[] groupHas = new bool[5];
        public bool hasAgents;
    }

    private CmpStats ComputeStats(Scenario sc)
    {
        var st = new CmpStats();
        var m = sc.log.meta;
        st.id = m.scenarioId;
        st.title = string.IsNullOrEmpty(m.title) ? m.scenarioId : m.title;
        st.t50 = m.t50;
        st.note = !string.IsNullOrEmpty(m.displayNote) ? m.displayNote : (m.stats ?? "");
        var rounds = sc.log.rounds;
        if (rounds == null || rounds.Length == 0) { st.means = new float[0]; return st; }
        st.rounds = rounds.Length;
        st.means = new float[rounds.Length];
        float peak = 0f;
        for (int i = 0; i < rounds.Length; i++)
        {
            float v = OverallMean(rounds[i]);
            st.means[i] = v;
            if (v > peak) peak = v;
        }
        st.finalMean = st.means[rounds.Length - 1];
        st.peakMean = peak;
        var last = rounds[rounds.Length - 1];
        for (int g = 0; g < 5; g++)
        {
            bool has = false;
            if (last.agents != null)
                foreach (var a in last.agents) if (a != null && a.group_id == GroupIds[g]) { has = true; break; }
            st.groupHas[g] = has;
            st.groupFinal[g] = has ? GroupMean(last, GroupIds[g]) : 0f;
        }
        if (last.agents != null)
        {
            st.hasAgents = true;
            int dis = 0;
            foreach (var a in last.agents) if (a != null && a.behavior == "disabled") dis++;
            st.disabledFinal = dis;
        }
        return st;
    }

    private void CycleCmp(string which, int dir)
    {
        int n = scenarios.Count;
        if (n == 0) return;
        bool isB = which == "B";
        string cur = isB ? cmpBId : cmpAId;
        int idx = ScenarioIndexById(cur);
        int lo = isB ? -1 : 0;
        int next = idx + dir;
        if (next < lo) next = n - 1;
        if (next >= n) next = lo;
        string nid = next < 0 ? "" : scenarios[next].log.meta.scenarioId;
        if (isB) cmpBId = nid; else cmpAId = nid;
        editorPending = Time.realtimeSinceStartup;
    }

    private void MakeCmpSelector(Transform parent, float y, string label, string id, bool allowNone)
    {
        string text = string.IsNullOrEmpty(id) ? (allowNone ? "（无：请选择或运行）" : "（无）") : "（已保存的结果）";
        int idx = ScenarioIndexById(id);
        if (idx >= 0)
        {
            var m = scenarios[idx].log.meta;
            text = string.IsNullOrEmpty(m.shortName) ? m.title : m.shortName;
        }
        TextAtTL(parent, "CmpL" + label, label, 16, Ink, TextAnchor.MiddleLeft, 14f, y, 22f, 26f);
        MakeChip(parent, "E_cmp" + label + "Prev", "◀", 38f, y, 30f, 26f, () => CycleCmp(label, -1), 12);
        var nt = TextAtTL(parent, "CmpN" + label, text, 13, Ink, TextAnchor.MiddleCenter, 72f, y, 326f, 26f);
        nt.horizontalOverflow = HorizontalWrapMode.Overflow;
        MakeChip(parent, "E_cmp" + label + "Next", "▶", 402f, y, 30f, 26f, () => CycleCmp(label, 1), 12);
    }

    private void DrawSeries(Transform parent, string key, float[] means, int maxN, float px, float py0, float pw, float ph, Color color)
    {
        if (means == null || means.Length < 2 || maxN < 2) return;
        float prevX = 0f, prevY = 0f;
        for (int i = 0; i < means.Length; i++)
        {
            float x = px + pw * i / (maxN - 1);
            float y = py0 + ph * (1f - Mathf.Clamp01(means[i]));
            if (i > 0)
            {
                float dx = x - prevX, dy = y - prevY;
                float len = Mathf.Sqrt(dx * dx + dy * dy);
                if (len > 0.01f)
                {
                    var seg = PanelAtTL(parent, "seg_" + key + i, color, prevX, prevY - 1.5f, len + 1f, 3f);
                    var rt = (RectTransform)seg.transform;
                    rt.localRotation = Quaternion.Euler(0f, 0f, -Mathf.Atan2(dy, dx) * Mathf.Rad2Deg);
                }
            }
            prevX = x; prevY = y;
        }
    }

    private static string SignedInt2(int v)
    {
        return v > 0 ? "+" + v.ToString(CultureInfo.InvariantCulture) : v.ToString(CultureInfo.InvariantCulture);
    }

    private void BuildComparePanel(Transform root)
    {
        var panel = ECard(root, "EditCompare", Parchment, 1363f, 204f, 452f, 800f);
        var pt = panel.transform;
        TextAtTL(pt, "Title", "结果对比", 19, Ink, TextAnchor.MiddleLeft, 14f, 8f, 200f, 26f);
        TextAtTL(pt, "Sub", "A 基准 · B 对照（Δ = B − A）", 12, MutedInk, TextAnchor.MiddleRight, 200f, 12f, 238f, 20f);

        if (string.IsNullOrEmpty(cmpAId) || ScenarioIndexById(cmpAId) < 0) cmpAId = editorSrcId ?? "";
        if (!string.IsNullOrEmpty(cmpBId) && ScenarioIndexById(cmpBId) < 0) cmpBId = "";
        if (string.IsNullOrEmpty(cmpBId) && !string.IsNullOrEmpty(lastEditorResultId) && ScenarioIndexById(lastEditorResultId) >= 0) cmpBId = lastEditorResultId;

        MakeCmpSelector(pt, 40f, "A", cmpAId, false);
        MakeCmpSelector(pt, 72f, "B", cmpBId, true);
        int ia = ScenarioIndexById(cmpAId), ib = ScenarioIndexById(cmpBId);
        CmpStats a = ia >= 0 ? ComputeStats(scenarios[ia]) : null;
        CmpStats b = ib >= 0 ? ComputeStats(scenarios[ib]) : null;

        // chart
        var chart = PanelAtTL(pt, "ChartBox", TileBg, 14f, 108f, 424f, 196f);
        TextAtTL(chart.transform, "C0", "群体平均信念轨迹（每轮）", 13, Ink, TextAnchor.MiddleLeft, 10f, 5f, 240f, 20f);
        var cl = TextAtTL(chart.transform, "CLeg", "A 深棕 · B 蓝 · 参考线 0.6", 11, MutedInk, TextAnchor.MiddleRight, 234f, 7f, 180f, 18f);
        cl.horizontalOverflow = HorizontalWrapMode.Overflow;
        float px = 34f, py0 = 26f, pw = 376f, ph = 142f;
        PanelAtTL(chart.transform, "Axis0", new Color(0.72f, 0.64f, 0.50f, 0.9f), px, py0 + ph, pw, 1.5f);
        PanelAtTL(chart.transform, "Axis06", new Color(0.70f, 0.42f, 0.16f, 0.75f), px, py0 + ph * 0.4f, pw, 1.5f);
        TextAtTL(chart.transform, "L06", "0.6", 11, GoldInk, TextAnchor.MiddleRight, 2f, py0 + ph * 0.4f - 9f, 28f, 18f);
        TextAtTL(chart.transform, "L10", "1.0", 11, MutedInk, TextAnchor.MiddleRight, 2f, py0 - 9f, 28f, 18f);
        TextAtTL(chart.transform, "L00", "0", 11, MutedInk, TextAnchor.MiddleRight, 2f, py0 + ph - 9f, 28f, 18f);
        int maxN = Mathf.Max(a != null ? a.rounds : 0, b != null ? b.rounds : 0);
        if (a != null) DrawSeries(chart.transform, "A", a.means, maxN, px, py0, pw, ph, EdCmpA);
        if (b != null) DrawSeries(chart.transform, "B", b.means, maxN, px, py0, pw, ph, EdCmpB);
        var xr = TextAtTL(chart.transform, "XR", maxN > 0 ? ("轮次 1–" + maxN) : "无数据", 11, MutedInk, TextAnchor.MiddleRight, 150f, 172f, 264f, 18f);
        xr.horizontalOverflow = HorizontalWrapMode.Overflow;
        if (maxN == 0) TextAtTL(chart.transform, "NoData", "选择一个场景作为 A 基准", 14, MutedInk, TextAnchor.MiddleCenter, 60f, 80f, 320f, 24f);

        // metric table
        float ty = 314f;
        TextAtTL(pt, "Th0", "指标", 13, MutedInk, TextAnchor.MiddleLeft, 16f, ty, 150f, 22f);
        TextAtTL(pt, "ThA", "A 基准", 13, EdCmpA, TextAnchor.MiddleRight, 170f, ty, 92f, 22f);
        TextAtTL(pt, "ThB", "B 对照", 13, EdCmpB, TextAnchor.MiddleRight, 266f, ty, 92f, 22f);
        TextAtTL(pt, "ThD", "Δ B−A", 13, MutedInk, TextAnchor.MiddleRight, 362f, ty, 74f, 22f);
        string[] labels = { "终局均值", "峰值均值", "首次跨线轮次", DisabledMetricLabel };
        for (int r = 0; r < 4; r++)
        {
            float ry = 338f + r * 26f;
            TextAtTL(pt, "MrL" + r, labels[r], 14, Ink, TextAnchor.MiddleLeft, 16f, ry, 152f, 24f);
            string va = "—", vb = "—", vd = "—";
            if (a != null)
            {
                if (r == 0) va = F3(a.finalMean);
                else if (r == 1) va = F3(a.peakMean);
                else if (r == 2) va = a.t50 > 0 ? a.t50.ToString(CultureInfo.InvariantCulture) : "未过线";
                else va = a.hasAgents ? a.disabledFinal.ToString(CultureInfo.InvariantCulture) : "—";
            }
            if (b != null)
            {
                if (r == 0) vb = F3(b.finalMean);
                else if (r == 1) vb = F3(b.peakMean);
                else if (r == 2) vb = b.t50 > 0 ? b.t50.ToString(CultureInfo.InvariantCulture) : "未过线";
                else vb = b.hasAgents ? b.disabledFinal.ToString(CultureInfo.InvariantCulture) : "—";
            }
            if (a != null && b != null)
            {
                if (r == 0) vd = Signed3(b.finalMean - a.finalMean);
                else if (r == 1) vd = Signed3(b.peakMean - a.peakMean);
                else if (r == 2) vd = (a.t50 > 0 && b.t50 > 0) ? SignedInt2(b.t50 - a.t50) : "—";
                else vd = (a.hasAgents && b.hasAgents) ? SignedInt2(b.disabledFinal - a.disabledFinal) : "—";
            }
            var ta = TextAtTL(pt, "MrA" + r, va, 14, EdCmpA, TextAnchor.MiddleRight, 170f, ry, 92f, 24f);
            ta.horizontalOverflow = HorizontalWrapMode.Overflow;
            var tb = TextAtTL(pt, "MrB" + r, vb, 14, EdCmpB, TextAnchor.MiddleRight, 266f, ry, 92f, 24f);
            tb.horizontalOverflow = HorizontalWrapMode.Overflow;
            var td = TextAtTL(pt, "MrD" + r, vd, 14, Ink, TextAnchor.MiddleRight, 362f, ry, 74f, 24f);
            td.horizontalOverflow = HorizontalWrapMode.Overflow;
        }

        // group finals
        TextAtTL(pt, "GrpHead2", "终局各组均值（A ｜ B ｜ Δ B−A）", 13, MutedInk, TextAnchor.MiddleLeft, 16f, 446f, 420f, 20f);
        for (int i = 0; i < 5; i++)
        {
            float gy = 468f + i * 24f;
            PanelAtTL(pt, "CmpSw" + i, GroupColors[i], 16f, gy + 4f, 6f, 14f);
            TextAtTL(pt, "CmpGl" + i, GroupIds[i] + " " + GroupLabels[i], 13, Ink, TextAnchor.MiddleLeft, 26f, gy, 92f, 22f);
            string ga = a != null && a.groupHas[i] ? F3(a.groupFinal[i]) : "—";
            string gb = b != null && b.groupHas[i] ? F3(b.groupFinal[i]) : "—";
            string gd = (a != null && b != null && a.groupHas[i] && b.groupHas[i]) ? Signed3(b.groupFinal[i] - a.groupFinal[i]) : "—";
            var gta = TextAtTL(pt, "CmpGa" + i, ga, 13, EdCmpA, TextAnchor.MiddleRight, 120f, gy, 92f, 22f);
            gta.horizontalOverflow = HorizontalWrapMode.Overflow;
            var gtb = TextAtTL(pt, "CmpGb" + i, gb, 13, EdCmpB, TextAnchor.MiddleRight, 216f, gy, 92f, 22f);
            gtb.horizontalOverflow = HorizontalWrapMode.Overflow;
            var gtd = TextAtTL(pt, "CmpGd" + i, gd, 13, Ink, TextAnchor.MiddleRight, 312f, gy, 126f, 22f);
            gtd.horizontalOverflow = HorizontalWrapMode.Overflow;
        }

        string noteA = a != null ? ("A · " + a.title + (string.IsNullOrEmpty(a.note) ? "" : "\n   " + a.note)) : "A · 未选择";
        string noteB = b != null ? ("B · " + b.title + (string.IsNullOrEmpty(b.note) ? "" : "\n   " + b.note))
            : "B · 未选择：点中间「运行此配置」，完成后新结果自动填到这里；也可用 ◀ ▶ 选任一场景作对照。";
        eCmpNoteText = TextAtTL(pt, "CmpNote", noteA + "\n" + noteB, 12, MutedInk, TextAnchor.UpperLeft, 16f, 600f, 420f, 128f);
        eCmpNoteText.verticalOverflow = VerticalWrapMode.Truncate;
        eCmpNoteText.lineSpacing = 1.02f;
        var hint2 = TextAtTL(pt, "CmpHint", "◀ ▶ 切换 A（基准）与 B（对照，可为空）；运行完成后 B 自动指向新结果。切页签不丢草稿。", 12, MutedInk, TextAnchor.UpperLeft, 16f, 738f, 420f, 40f);
        hint2.lineSpacing = 1.0f;
    }

    // ---- smoke helpers (used by --editor-smoke) -------------------------------------------

    private bool ClickRect(RectTransform rt)
    {
        if (rt == null) return false;
        Vector3 world = rt.TransformPoint(rt.rect.center);
        Vector2 sp = RectTransformUtility.WorldToScreenPoint(null, world);
        HandleEditorClick(sp);
        return true;
    }

    private bool ClickChipByName(string name)
    {
        Image img;
        if (!eChipImgs.TryGetValue(name, out img) || img == null) return false;
        return ClickRect((RectTransform)img.transform);
    }

    private bool SetSliderKey(string key, float v)
    {
        for (int i = 0; i < eSliders.Count; i++)
        {
            if (eSliders[i].key != key) continue;
            ApplySlider(eSliders[i], v);
            editorPending = Time.realtimeSinceStartup;
            RefreshEditSummary();
            return true;
        }
        return false;
    }

    private bool SetFieldEndEdit(string name, string text)
    {
        InputField f;
        if (!eInputs.TryGetValue(name, out f) || f == null) return false;
        f.text = text;
        f.onEndEdit.Invoke(f.text);
        return true;
    }

    private bool SetFieldTextOnly(string name, string text)
    {
        InputField f;
        if (!eInputs.TryGetValue(name, out f) || f == null) return false;
        f.text = text;
        return true;
    }

    private IEnumerator EdWait()
    {
        yield return new WaitForSecondsRealtime(0.18f);
        yield return null;
        yield return null;
    }

    // --editor-smoke: drives the real step-3 editor once (edit params + 3 interventions on
    // seq_k8, run the config through sandbox_runner.py, switch modes to verify the draft, then
    // trigger a validation error), capturing stills into capture_editor/ plus ed_summary.txt.
    private IEnumerator EditorSmokeRoutine()
    {
        var dir = Path.Combine(Application.dataPath, "..", "capture_editor");
        if (Directory.Exists(dir)) Directory.Delete(dir, true);
        Directory.CreateDirectory(dir);
        var rep = new StringBuilder();
        rep.AppendLine("repo=" + (sandboxRepo ?? "null"));
        rep.AppendLine("scenarios=" + scenarios.Count);
        yield return null;
        int k8 = ScenarioIndexById("seq_k8");
        if (k8 < 0) k8 = 0;
        ActivateScenario(k8);
        SetMode(2);
        yield return new WaitForSecondsRealtime(0.25f);
        rep.AppendLine("editMode=" + editMode + " src=" + editorSrcId + " cfg=" + (editorCfg != null) + " editRootActive=" + (editRoot != null && editRoot.activeSelf));
        yield return Snap(dir, "ed_01_initial.png");
        if (editorCfg == null)
        {
            rep.AppendLine("error=no editorCfg");
            File.WriteAllText(Path.Combine(dir, "ed_summary.txt"), rep.ToString(), Encoding.UTF8);
            Application.Quit();
            yield break;
        }
        rep.AppendLine("initial_json=" + editorCfg.ToJson());

        rep.AppendLine("act rounds=" + SetSliderKey("rounds", 12f));
        yield return EdWait();
        rep.AppendLine("after_rounds=" + editorCfg.rounds);

        rep.AppendLine("act seed=" + SetFieldEndEdit("E_seed", "7"));
        yield return EdWait();
        rep.AppendLine("after_seed=" + editorCfg.seed);

        rep.AppendLine("act cntD=" + SetFieldEndEdit("E_cnt_D", "30"));
        yield return EdWait();
        rep.AppendLine("after_cntD=" + editorCfg.counts[3] + " total=" + editorCfg.TotalAgents());

        rep.AppendLine("act gbD=" + SetSliderKey("gb_D", 0.30f));
        yield return EdWait();
        rep.AppendLine("act ms=" + SetSliderKey("ms_rounds", 10f));
        yield return EdWait();
        rep.AppendLine("beliefD=" + Num(editorCfg.beliefs[3]) + " ms=" + editorCfg.multiSourceRounds);

        // iv01 · media publish at R4
        rep.AppendLine("act addMedia=" + ClickChipByName("E_addMedia"));
        yield return EdWait();
        rep.AppendLine("act r1=" + SetSliderKey("iv_round", 4f)); yield return EdWait();
        rep.AppendLine("act outlet=" + ClickChipByName("E_outlet_company_blog")); yield return EdWait();
        rep.AppendLine("act sdqc1=" + ClickChipByName("E_sdqc_Deny")); yield return EdWait();
        rep.AppendLine("act stance1=" + SetSliderKey("iv_stance", 0.85f)); yield return EdWait();
        rep.AppendLine("act credDef=" + ClickChipByName("iv_cred_def")); yield return EdWait();
        rep.AppendLine("act cred1=" + SetSliderKey("iv_cred", 0.45f)); yield return EdWait();
        rep.AppendLine("act txt1=" + SetFieldTextOnly("E_ivText", "公司公告：智能手表并未上传隐私数据，相关传闻不实。"));
        yield return EdWait();
        yield return Snap(dir, "ed_02_media_iv.png");

        // iv02 · agent private publish at R3 (early enough that recipients are still below the
        // 0.60 selective-exposure cutoff, so the engine actually delivers it)
        rep.AppendLine("act addAgent=" + ClickChipByName("E_addAgent"));
        yield return EdWait();
        rep.AppendLine("act r2=" + SetSliderKey("iv_round", 3f)); yield return EdWait();
        rep.AppendLine("act vis=" + ClickChipByName("E_vis_private")); yield return EdWait();
        rep.AppendLine("act kind=" + ClickChipByName("E_kind_debunk")); yield return EdWait();
        rep.AppendLine("act sdqc2=" + ClickChipByName("E_sdqc_Comment")); yield return EdWait();
        rep.AppendLine("act stance2=" + SetSliderKey("iv_stance", 0.2f)); yield return EdWait();
        rep.AppendLine("act rc1=" + ClickChipByName("E_rcpt_D-2")); yield return EdWait();
        rep.AppendLine("act rc2=" + ClickChipByName("E_rcpt_D-3")); yield return EdWait();
        rep.AppendLine("act txt2=" + SetFieldTextOnly("E_ivText", "内部通知：请尽快关闭手表的健康数据上传开关。"));
        yield return EdWait();
        yield return Snap(dir, "ed_03_agent_iv.png");

        // iv03 · retract multi_source at R9
        rep.AppendLine("act addRetract=" + ClickChipByName("E_addRetract"));
        yield return EdWait();
        rep.AppendLine("act tgt=" + ClickChipByName("E_tgt_multi_source")); yield return EdWait();
        rep.AppendLine("act r3=" + SetSliderKey("iv_round", 9f)); yield return EdWait();
        yield return Snap(dir, "ed_04_retract_iv.png");

        rep.AppendLine("config_json=" + editorCfg.ToJson());
        var diffs = EdDiff(editorCfg, editorBase);
        rep.AppendLine("diff_count=" + diffs.Count);
        rep.AppendLine("diffs=" + string.Join(" | ", diffs.ToArray()));
        yield return Snap(dir, "ed_05_before_run.png");

        float t0 = Time.realtimeSinceStartup;
        rep.AppendLine("act run=" + ClickChipByName("E_run"));
        yield return new WaitForSecondsRealtime(0.3f);
        rep.AppendLine("run_started=" + (sandboxProc != null) + " banner=" + (sandboxBannerText != null ? sandboxBannerText.text : ""));
        bool mid = false;
        while (sandboxProc != null && Time.realtimeSinceStartup - t0 < 480f)
        {
            PollSandbox(true);
            if (!mid && sandboxProgress != null && sandboxProgress.stage == "run" && sandboxProgress.round >= 3)
            {
                mid = true;
                yield return Snap(dir, "ed_06_progress.png");
            }
            yield return null;
        }
        PollSandbox(true);
        float wall = Time.realtimeSinceStartup - t0;
        rep.AppendLine("run_state=" + sandboxState + " wall=" + wall.ToString("0.0", CultureInfo.InvariantCulture));
        if (sandboxProgress != null)
            rep.AppendLine("progress: stage=" + sandboxProgress.stage + " id=" + sandboxProgress.scenarioId
                + " round=" + sandboxProgress.round + "/" + sandboxProgress.rounds
                + " final=" + sandboxProgress.final.ToString("0.000000", CultureInfo.InvariantCulture)
                + " t50=" + sandboxProgress.t50 + " path=" + sandboxProgress.path);
        rep.AppendLine("done_banner=" + (sandboxBannerText != null ? sandboxBannerText.text : ""));
        rep.AppendLine("after_run: cur=" + (LogScenarioId() ?? "-") + " edit=" + editMode + " curScn=" + curScn
            + " scenarios=" + scenarios.Count + " lastResult=" + lastEditorResultId + " cmpB=" + cmpBId);
        yield return new WaitForSecondsRealtime(0.5f);
        yield return Snap(dir, "ed_07_done_compare.png");

        // draft survives a mode round-trip
        string before = editorCfg != null ? editorCfg.ToJson() : "";
        SetMode(0);
        yield return new WaitForSecondsRealtime(0.15f); yield return null;
        SetMode(2);
        yield return new WaitForSecondsRealtime(0.2f); yield return null;
        rep.AppendLine("draft_roundtrip=" + (editorCfg != null && editorCfg.ToJson() == before) + " editMode=" + editMode);
        yield return Snap(dir, "ed_08_draft.png");

        // error path: clear iv01 text and run again — runner must reject with a banner
        editorSelIvId = "iv01";
        RebuildEditor();
        yield return null; yield return null;
        rep.AppendLine("act clearTxt=" + SetFieldTextOnly("E_ivText", ""));
        yield return EdWait();
        float t1 = Time.realtimeSinceStartup;
        rep.AppendLine("act run2=" + ClickChipByName("E_run"));
        yield return new WaitForSecondsRealtime(0.3f);
        while (sandboxProc != null && Time.realtimeSinceStartup - t1 < 90f) { PollSandbox(true); yield return null; }
        PollSandbox(true);
        yield return new WaitForSecondsRealtime(0.4f);
        rep.AppendLine("err_state=" + sandboxState + " err_banner=" + (sandboxBannerText != null ? sandboxBannerText.text : ""));
        yield return Snap(dir, "ed_09_error.png");

        foreach (var s in scenarios)
            rep.AppendLine("tab=" + s.log.meta.order + " " + s.log.meta.scenarioId + " short=" + s.log.meta.shortName + (s.fromSandbox ? " [sandbox]" : ""));
        File.WriteAllText(Path.Combine(dir, "ed_summary.txt"), rep.ToString(), Encoding.UTF8);
        Application.Quit();
    }
}
