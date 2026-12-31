using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;
using UnityEngine.UI;

// Scenario-pack editor (4th mode "剧本"): edit scenarios/packs/<id>.json + its fact script
// scenarios/<script>.json in the player — groups / outlets / copy templates on the left, the
// event table in the middle, 另存为 + 体检 + 试跑 on the right. Nothing here changes engine math:
// saving writes the same pack/script JSON layout pack.py reads, and 试跑 runs
// scripts/sandbox_runner.py --base <pack_id> exactly like the CLI. Built-in packs
// (smartwatch_privacy, example_rumor) are read-only; edits go to a new id via 另存为.
public partial class LogDrivenDemo : MonoBehaviour
{
    private const float PkLeftX = 105f, PkMidX = 790f, PkRightX = 1359f, PkTop = 204f, PkH = 800f;
    private const float PkLeftW = 672f, PkMidW = 560f, PkRightW = 456f;

    private bool packMode;
    private GameObject packRoot;
    private PNode packTree, scriptTree;
    private string packId = "", packFilePath = "", scriptFilePath = "";
    private string packSavedPackJson = "", packSavedScriptJson = "";
    private bool packBuiltin;
    private int packSelEvent = -1;
    private string packSaveAsId = "";
    private string packRunSeedText = "0", packRunRoundsText = "12";
    private readonly Dictionary<string, string> packRunKnobs = new Dictionary<string, string>();
    private bool packPending;
    private float packPendingAt;
    private bool packRebuilding;
    private bool packSmoke;
    private Image packBtnImg;
    private Text packBtnText, packStatusText, packSaveNoteText;
    private RectTransform packBtnRt;
    private string packLastSaveMsg = "";
    private int packLastSaveKind;

    private static readonly Color PkOkColor = new Color(0.14f, 0.42f, 0.20f, 1f);

    // ---- ordered JSON tree (packs + scripts use arbitrary key dicts; JsonUtility can't round-trip them) ----

    private sealed class PNode
    {
        public const int KNull = 0, KBool = 1, KNum = 2, KStr = 3, KArr = 4, KObj = 5;
        public int kind;
        public bool b;
        public double num;
        public bool isInt;
        public string str;
        public List<PNode> arr;
        public List<string> keys;
        public List<PNode> vals;

        public static PNode Null() { return new PNode { kind = KNull }; }
        public static PNode Bool(bool v) { return new PNode { kind = KBool, b = v }; }
        public static PNode Str(string v) { return new PNode { kind = KStr, str = v ?? "" }; }
        public static PNode Int(int v) { return new PNode { kind = KNum, num = v, isInt = true }; }
        public static PNode Num(double v)
        {
            bool whole = Math.Abs(v - Math.Round(v)) < 1e-12 && Math.Abs(v) < 1e15;
            return new PNode { kind = KNum, num = v, isInt = whole };
        }
        public static PNode Arr() { return new PNode { kind = KArr, arr = new List<PNode>() }; }
        public static PNode Obj() { return new PNode { kind = KObj, keys = new List<string>(), vals = new List<PNode>() }; }

        public int Count { get { return kind == KArr && arr != null ? arr.Count : 0; } }
        public PNode At(int i) { return kind == KArr && arr != null && i >= 0 && i < arr.Count ? arr[i] : null; }
        public void Add(PNode v) { if (kind == KArr && arr != null) arr.Add(v); }
        public void RemoveAt(int i) { if (kind == KArr && arr != null && i >= 0 && i < arr.Count) arr.RemoveAt(i); }

        public PNode Get(string key)
        {
            if (kind != KObj || keys == null) return null;
            for (int i = 0; i < keys.Count; i++) if (keys[i] == key) return vals[i];
            return null;
        }
        public bool Has(string key) { return Get(key) != null; }
        public void Set(string key, PNode v)
        {
            if (kind != KObj) return;
            for (int i = 0; i < keys.Count; i++) if (keys[i] == key) { vals[i] = v; return; }
            keys.Add(key); vals.Add(v);
        }
        public void RemoveKey(string key)
        {
            if (kind != KObj) return;
            for (int i = 0; i < keys.Count; i++) if (keys[i] == key) { keys.RemoveAt(i); vals.RemoveAt(i); return; }
        }
        public PNode Ensure(string key, int k)
        {
            var v = Get(key);
            if (v != null && v.kind == k) return v;
            v = k == KObj ? Obj() : Arr();
            Set(key, v);
            return v;
        }
        public string S(string key, string def)
        {
            var v = Get(key);
            if (v == null) return def;
            if (v.kind == KStr) return v.str;
            if (v.kind == KNum) return SerNum(v);
            if (v.kind == KBool) return v.b ? "true" : "false";
            return def;
        }
        public double N(string key, double def)
        {
            var v = Get(key);
            if (v == null) return def;
            if (v.kind == KNum) return v.num;
            if (v.kind == KStr)
            {
                double d;
                if (double.TryParse(v.str.Trim(), NumberStyles.Float, CultureInfo.InvariantCulture, out d)) return d;
            }
            return def;
        }
        public int I(string key, int def)
        {
            var v = Get(key);
            if (v == null) return def;
            if (v.kind == KNum) return (int)Math.Round(v.num);
            if (v.kind == KStr)
            {
                int n;
                if (int.TryParse(v.str.Trim(), NumberStyles.Integer, CultureInfo.InvariantCulture, out n)) return n;
            }
            return def;
        }

        public static string SerNum(PNode n)
        {
            if (n.isInt) return ((long)Math.Round(n.num)).ToString(CultureInfo.InvariantCulture);
            return n.num.ToString("G15", CultureInfo.InvariantCulture);
        }

        public static PNode Parse(string s)
        {
            int i = 0;
            return ParseValue(s, ref i);
        }

        private static void Ws(string s, ref int i)
        {
            while (i < s.Length && (s[i] == ' ' || s[i] == '\t' || s[i] == '\n' || s[i] == '\r' || s[i] == '\uFEFF')) i++;
        }

        private static PNode ParseValue(string s, ref int i)
        {
            Ws(s, ref i);
            if (i >= s.Length) return Null();
            char c = s[i];
            if (c == '{')
            {
                var o = Obj();
                i++;
                Ws(s, ref i);
                if (i < s.Length && s[i] == '}') { i++; return o; }
                while (i < s.Length)
                {
                    Ws(s, ref i);
                    if (i >= s.Length || s[i] != '"') break;
                    string key = ParseString(s, ref i);
                    Ws(s, ref i);
                    if (i < s.Length && s[i] == ':') i++;
                    PNode val = ParseValue(s, ref i);
                    int dup = o.keys.IndexOf(key);
                    if (dup >= 0) o.vals[dup] = val;
                    else { o.keys.Add(key); o.vals.Add(val); }
                    Ws(s, ref i);
                    if (i < s.Length && s[i] == ',') { i++; continue; }
                    if (i < s.Length && s[i] == '}') { i++; break; }
                    break;
                }
                return o;
            }
            if (c == '[')
            {
                var a = Arr();
                i++;
                Ws(s, ref i);
                if (i < s.Length && s[i] == ']') { i++; return a; }
                while (i < s.Length)
                {
                    a.arr.Add(ParseValue(s, ref i));
                    Ws(s, ref i);
                    if (i < s.Length && s[i] == ',') { i++; continue; }
                    if (i < s.Length && s[i] == ']') { i++; break; }
                    break;
                }
                return a;
            }
            if (c == '"') return Str(ParseString(s, ref i));
            if (string.CompareOrdinal(s, i, "true", 0, 4) == 0) { i += 4; return Bool(true); }
            if (string.CompareOrdinal(s, i, "false", 0, 5) == 0) { i += 5; return Bool(false); }
            if (string.CompareOrdinal(s, i, "null", 0, 4) == 0) { i += 4; return Null(); }
            int st = i;
            while (i < s.Length && "+-0123456789.eE".IndexOf(s[i]) >= 0) i++;
            if (i == st) { i++; return Null(); }
            string tok = s.Substring(st, i - st);
            double dbl;
            if (!double.TryParse(tok, NumberStyles.Float, CultureInfo.InvariantCulture, out dbl)) return Null();
            return new PNode { kind = KNum, num = dbl, isInt = tok.IndexOfAny(new[] { '.', 'e', 'E' }) < 0 };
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

        public string ToJson(bool pretty)
        {
            var sb = new StringBuilder();
            Write(sb, this, 0, pretty);
            return sb.ToString();
        }

        private static void Indent(StringBuilder sb, int n)
        {
            for (int i = 0; i < n; i++) sb.Append("  ");
        }

        private static void Write(StringBuilder sb, PNode n, int ind, bool pretty)
        {
            if (n == null) { sb.Append("null"); return; }
            switch (n.kind)
            {
                case KNull: sb.Append("null"); break;
                case KBool: sb.Append(n.b ? "true" : "false"); break;
                case KNum: sb.Append(SerNum(n)); break;
                case KStr: sb.Append(JStr(n.str)); break;
                case KArr:
                    {
                        if (n.arr == null || n.arr.Count == 0) { sb.Append("[]"); break; }
                        bool inline = !pretty;
                        if (pretty)
                        {
                            inline = true;
                            foreach (var c in n.arr)
                                if (c != null && (c.kind == KObj || c.kind == KArr)) { inline = false; break; }
                        }
                        if (inline)
                        {
                            sb.Append("[");
                            for (int i = 0; i < n.arr.Count; i++)
                            {
                                if (i > 0) sb.Append(", ");
                                Write(sb, n.arr[i], ind, false);
                            }
                            sb.Append("]");
                        }
                        else
                        {
                            sb.Append("[\n");
                            for (int i = 0; i < n.arr.Count; i++)
                            {
                                Indent(sb, ind + 1);
                                Write(sb, n.arr[i], ind + 1, true);
                                sb.Append(i + 1 < n.arr.Count ? ",\n" : "\n");
                            }
                            Indent(sb, ind);
                            sb.Append("]");
                        }
                        break;
                    }
                case KObj:
                    {
                        if (n.keys == null || n.keys.Count == 0) { sb.Append("{}"); break; }
                        if (!pretty)
                        {
                            sb.Append("{");
                            for (int i = 0; i < n.keys.Count; i++)
                            {
                                if (i > 0) sb.Append(", ");
                                sb.Append(JStr(n.keys[i])).Append(": ");
                                Write(sb, n.vals[i], ind, false);
                            }
                            sb.Append("}");
                            break;
                        }
                        sb.Append("{\n");
                        for (int i = 0; i < n.keys.Count; i++)
                        {
                            Indent(sb, ind + 1);
                            sb.Append(JStr(n.keys[i])).Append(": ");
                            Write(sb, n.vals[i], ind + 1, true);
                            sb.Append(i + 1 < n.keys.Count ? ",\n" : "\n");
                        }
                        Indent(sb, ind);
                        sb.Append("}");
                        break;
                    }
            }
        }
    }

    private static PNode PEnsurePath(PNode root, params string[] keys)
    {
        var cur = root;
        foreach (var k in keys) cur = cur.Ensure(k, PNode.KObj);
        return cur;
    }

    private static string PkF(double v) { return v.ToString("0.####", CultureInfo.InvariantCulture); }
    private static double Clamp01(double v) { return v < 0 ? 0 : (v > 1 ? 1 : v); }

    private static string PkPreview(string t)
    {
        t = (t ?? "").Replace("\n", " ").Replace("\r", " ").Trim();
        if (t.Length > 34) t = t.Substring(0, 34) + "…";
        return t;
    }

    private static string PkResolveRel(string baseDir, string rel)
    {
        var parts = new List<string>();
        foreach (var seg in (baseDir + "/" + (rel ?? "").Replace('\\', '/')).Split('/'))
        {
            if (seg.Length == 0 || seg == ".") continue;
            if (seg == "..") { if (parts.Count > 0) parts.RemoveAt(parts.Count - 1); continue; }
            parts.Add(seg);
        }
        return string.Join("/", parts.ToArray());
    }

    private static bool IsValidPackId(string s)
    {
        if (string.IsNullOrEmpty(s)) return false;
        foreach (char c in s)
        {
            bool ok = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || c == '-';
            if (!ok) return false;
        }
        return true;
    }

    private static bool IsBuiltinPack(string id)
    {
        return id == "smartwatch_privacy" || id == "example_rumor";
    }

    // ---- human wording for the pack editor (titles / roles / outlets / events from the pack's own labels) ----

    private string PackTitleOf(string id)
    {
        if (id == packId && packTree != null)
        {
            string cur = packTree.S("title", "");
            if (!string.IsNullOrEmpty(cur)) return cur;
        }
        if (!string.IsNullOrEmpty(sandboxRepo))
        {
            try
            {
                string full = Path.Combine(sandboxRepo, "scenarios", "packs", id + ".json");
                if (File.Exists(full))
                {
                    var tree = PNode.Parse(File.ReadAllText(full, Encoding.UTF8));
                    if (tree != null && tree.kind == PNode.KObj)
                    {
                        string t = tree.S("title", "");
                        if (!string.IsNullOrEmpty(t)) return t;
                    }
                }
            }
            catch (Exception) { }
        }
        return id;
    }

    private string PackTitle()
    {
        if (packTree == null) return "";
        string t = packTree.S("title", "");
        return string.IsNullOrEmpty(t) ? PackTitleOf(packId) : t;
    }

    private string PkRoleLabel(string role)
    {
        if (string.IsNullOrEmpty(role)) return "";
        var lr = packTree != null ? packTree.Get("labels") : null;
        var rr = lr != null ? lr.Get("roles") : null;
        if (rr != null && rr.kind == PNode.KObj)
        {
            string l = rr.S(role, "");
            if (!string.IsNullOrEmpty(l)) return l;
        }
        string fallback;
        return RoleLabels.TryGetValue(role, out fallback) ? fallback : role;
    }

    private string PkBehaviorLabel(string b)
    {
        if (string.IsNullOrEmpty(b)) return "";
        var lab = packTree != null ? packTree.Get("labels") : null;
        var bb = lab != null ? lab.Get("behaviors") : null;
        if (bb != null && bb.kind == PNode.KObj)
        {
            string l = bb.S(b, "");
            if (!string.IsNullOrEmpty(l)) return l;
        }
        string g = BehaviorLabel(b);
        return g == b ? b : g;
    }

    private string PkOutletName(string oid)
    {
        var outs = packTree != null ? packTree.Get("outlets") : null;
        if (outs != null && outs.kind == PNode.KArr)
            for (int i = 0; i < outs.Count; i++)
            {
                var o = outs.At(i);
                if (o == null || o.kind != PNode.KObj) continue;
                if (o.S("outlet_id", "") == oid)
                {
                    string l = o.S("label", "");
                    return string.IsNullOrEmpty(l) ? oid : l;
                }
            }
        return oid;
    }

    private static string PkOutletKindLabel(string kind)
    {
        switch (kind)
        {
            case "media": return "媒体";
            case "company": return "公司";
            case "independent": return "独立机构";
        }
        return string.IsNullOrEmpty(kind) ? "—" : kind;
    }

    private string PkEventLabel(PNode e)
    {
        string id = e.S("id", "");
        var lab = packTree != null ? packTree.Get("labels") : null;
        var ev = lab != null ? lab.Get("events") : null;
        if (ev != null && ev.kind == PNode.KObj)
        {
            string l = ev.S(id, "");
            if (!string.IsNullOrEmpty(l)) return l;
        }
        string k = KindLabel(e.S("kind", "comment"));
        return string.IsNullOrEmpty(k) || k == "—" ? "事件" : k;
    }

    private static readonly string[] PkKinds =
    {
        "comment", "debunk", "rumor", "question", "speech", "announcement", "action",
        "media", "report", "takedown", "news", "post", "prebunk"
    };

    private void PkCycleKind(PNode e, int dir)
    {
        string cur = e.S("kind", "comment");
        int idx = Array.IndexOf(PkKinds, cur);
        if (idx < 0) idx = 0;
        else idx = ((idx + dir) % PkKinds.Length + PkKinds.Length) % PkKinds.Length;
        e.Set("kind", PNode.Str(PkKinds[idx]));
        QueuePackRebuild();
    }

    private static string PkActionLabel(string a)
    {
        switch (a)
        {
            case "takedown": return "平台下架话题";
        }
        return string.IsNullOrEmpty(a) ? "" : a;
    }

    private static string LastNonEmptyLine(string s)
    {
        if (string.IsNullOrEmpty(s)) return "";
        var lines = s.Replace("\r", "").Split('\n');
        for (int i = lines.Length - 1; i >= 0; i--)
        {
            string t = lines[i].Trim();
            if (t.Length > 0) return t;
        }
        return "";
    }

    private static string PkKnobHint(PNode spec)
    {
        if (spec == null || spec.kind != PNode.KObj) return "";
        string type = spec.S("type", "float");
        string min = spec.S("min", "0"), max = spec.S("max", "rounds");
        if (min == "rounds") min = "总轮数";
        if (max == "rounds") max = "总轮数";
        var dv = spec.Get("default");
        string def;
        if (dv == null || dv.kind == PNode.KNull) def = "空";
        else if (dv.kind == PNode.KStr) def = dv.str;
        else if (dv.kind == PNode.KNum) def = PNode.SerNum(dv);
        else if (dv.kind == PNode.KBool) def = dv.b ? "开" : "关";
        else def = "?";
        return (type == "int" ? "整数 " : "小数 ") + min + "–" + max + " · 默认 " + def;
    }

    private static double PkBound(string s, double fallback, int rounds)
    {
        if (string.IsNullOrEmpty(s)) return fallback;
        if (s == "rounds") return rounds;
        double d;
        return double.TryParse(s, NumberStyles.Float, CultureInfo.InvariantCulture, out d) ? d : fallback;
    }

    // ---- pack list / load / save / check --------------------------------------------------

    private List<string> ScanPackIds()
    {
        var ids = new List<string>();
        if (string.IsNullOrEmpty(sandboxRepo)) return ids;
        string dir = Path.Combine(sandboxRepo, "scenarios", "packs");
        if (!Directory.Exists(dir)) return ids;
        foreach (var f in Directory.GetFiles(dir, "*.json")) ids.Add(Path.GetFileNameWithoutExtension(f));
        ids.Sort(StringComparer.Ordinal);
        return ids;
    }

    private string DefaultPackId()
    {
        var ids = ScanPackIds();
        if (ids.Contains("example_rumor")) return "example_rumor";
        if (ids.Contains("smartwatch_privacy")) return "smartwatch_privacy";
        return ids.Count > 0 ? ids[0] : "";
    }

    private string SuggestNewPackId(string baseId)
    {
        for (int n = 2; n < 100; n++)
        {
            string cand = baseId + "_v" + n.ToString(CultureInfo.InvariantCulture);
            if (string.IsNullOrEmpty(sandboxRepo) || !File.Exists(Path.Combine(sandboxRepo, "scenarios", "packs", cand + ".json"))) return cand;
        }
        return baseId + "_new";
    }

    private string FirstAgentId()
    {
        var gs = packTree != null ? packTree.Get("groups") : null;
        string gid = gs != null && gs.Count > 0 && gs.At(0) != null ? gs.At(0).S("group_id", "A") : "A";
        return gid + "-1";
    }

    private bool LoadPackById(string id)
    {
        if (string.IsNullOrEmpty(sandboxRepo))
        {
            ShowSandboxBanner(2, "未找到引擎目录——无法读取剧本包（请从仓库的 unity_viewer/Build 启动）", 10f);
            return false;
        }
        string full = Path.Combine(sandboxRepo, "scenarios", "packs", id + ".json");
        if (!File.Exists(full))
        {
            ShowSandboxBanner(2, "找不到剧本包「" + id + "」", 8f);
            return false;
        }
        try
        {
            var tree = PNode.Parse(File.ReadAllText(full, Encoding.UTF8));
            if (tree == null || tree.kind != PNode.KObj)
            {
                ShowSandboxBanner(2, "剧本包「" + id + "」的文件格式不对", 8f);
                return false;
            }
            string scriptRef = tree.S("script_file", "");
            PNode script = null;
            string srel = "";
            if (!string.IsNullOrEmpty(scriptRef))
            {
                srel = PkResolveRel("scenarios/packs", scriptRef);
                string sfull = Path.Combine(sandboxRepo, srel.Replace('/', Path.DirectorySeparatorChar));
                if (File.Exists(sfull)) script = PNode.Parse(File.ReadAllText(sfull, Encoding.UTF8));
            }
            if (script == null || script.kind != PNode.KObj)
            {
                ShowSandboxBanner(2, "剧本包「" + id + "」的事实脚本读不到或格式不对", 10f);
                return false;
            }
            packTree = tree;
            scriptTree = script;
            packId = tree.S("pack_id", id);
            packFilePath = "scenarios/packs/" + id + ".json";
            scriptFilePath = srel;
            packSavedPackJson = tree.ToJson(true);
            packSavedScriptJson = script.ToJson(true);
            packBuiltin = IsBuiltinPack(packId);
            var evs = scriptTree.Get("events");
            packSelEvent = evs != null && evs.Count > 0 ? 0 : -1;
            packSaveAsId = SuggestNewPackId(packId);
            packRunSeedText = "0";
            packRunRoundsText = "12";
            packRunKnobs.Clear();
            var knobs = tree.Get("knobs");
            if (knobs != null && knobs.kind == PNode.KObj)
            {
                for (int i = 0; i < knobs.keys.Count; i++)
                {
                    var spec = knobs.vals[i];
                    var dv = spec != null && spec.kind == PNode.KObj ? spec.Get("default") : null;
                    string v = "";
                    if (dv != null && dv.kind == PNode.KStr) v = dv.str;
                    else if (dv != null && dv.kind == PNode.KNum) v = PNode.SerNum(dv);
                    else if (dv != null && dv.kind == PNode.KBool) v = dv.b ? "true" : "false";
                    packRunKnobs[knobs.keys[i]] = v;
                }
            }
            packLastSaveMsg = "";
            packLastSaveKind = 0;
            QueuePackRebuild();
            return true;
        }
        catch (Exception exc)
        {
            ShowSandboxBanner(2, "读取剧本包「" + id + "」失败：" + exc.Message, 10f);
            return false;
        }
    }

    private void SyncPackLabels()
    {
        if (packTree == null) return;
        var groups = packTree.Get("groups");
        if (groups == null || groups.kind != PNode.KArr) return;
        var labels = packTree.Ensure("labels", PNode.KObj);
        var lg = labels.Ensure("groups", PNode.KObj);
        var lr = labels.Ensure("roles", PNode.KObj);
        for (int i = 0; i < groups.Count; i++)
        {
            var g = groups.At(i);
            if (g == null || g.kind != PNode.KObj) continue;
            string gid = g.S("group_id", ""), label = g.S("label", ""), role = g.S("role", "");
            if (gid.Length > 0 && label.Length > 0) lg.Set(gid, PNode.Str(label));
            if (role.Length > 0 && label.Length > 0) lr.Set(role, PNode.Str(label));
        }
    }

    private bool PackIsDirty()
    {
        if (packTree == null || scriptTree == null) return false;
        return packTree.ToJson(true) != packSavedPackJson || scriptTree.ToJson(true) != packSavedScriptJson;
    }

    private void RefreshPackStatus()
    {
        if (packTree == null) return;
        bool dirty = PackIsDirty();
        if (packStatusText != null)
        {
            string s = (packBuiltin ? "内置包 · 只读" : "自建包 · 可保存") + (dirty ? " · ● 有未保存改动" : " · 与磁盘一致");
            if (packStatusText.text != s) packStatusText.text = s;
            packStatusText.color = dirty ? EdWarn : (packBuiltin ? MutedInk : PkOkColor);
        }
        if (packMode && statusBadgeText != null)
            statusBadgeText.text = "剧本 · " + (string.IsNullOrEmpty(packId) ? "—" : PackTitle()) + (dirty ? " · 未保存改动" : (packBuiltin ? " · 内置只读" : ""));
        if (packMode && descText != null)
        {
            string d = "剧本模式 · 编辑剧本包与事实脚本（左：人群 / 出口 / 台词模板 · 中：事件表 · 右：另存为与试跑）";
            if (descText.text != d) descText.text = d;
            string st = "内置包只读，改动请先「另存为新包」；另存和试跑前会自动体检 · 试跑在后台运行，完成后新场景出现在页签末尾（按 F2 可刷新页签）";
            if (statsText != null && statsText.text != st) statsText.text = st;
        }
    }

    // --print-config 体检: loads the pack through pack.py + normalizes the default config in a
    // child python process; returns the runner's error line when it fails.
    private bool PackCheck(string id, out string msg)
    {
        msg = "";
        string py = Environment.GetEnvironmentVariable("COGMEM_PYTHON");
        if (string.IsNullOrEmpty(py)) py = "python";
        var psi = new System.Diagnostics.ProcessStartInfo();
        psi.FileName = py;
        psi.Arguments = "-u scripts/sandbox_runner.py --base " + id + " --print-config";
        psi.WorkingDirectory = sandboxRepo;
        psi.UseShellExecute = false;
        psi.CreateNoWindow = true;
        psi.RedirectStandardOutput = true;
        psi.RedirectStandardError = true;
        try { psi.StandardOutputEncoding = Encoding.UTF8; psi.StandardErrorEncoding = Encoding.UTF8; } catch (Exception) { }
        psi.EnvironmentVariables["PYTHONPATH"] = Path.Combine(sandboxRepo, "src");
        psi.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
        psi.EnvironmentVariables["PYTHONUTF8"] = "1";
        var so = new StringBuilder();
        var se = new StringBuilder();
        var proc = new System.Diagnostics.Process();
        proc.StartInfo = psi;
        proc.OutputDataReceived += (s, e) => { if (e.Data != null) lock (so) so.AppendLine(e.Data); };
        proc.ErrorDataReceived += (s, e) => { if (e.Data != null) lock (se) se.AppendLine(e.Data); };
        try
        {
            proc.Start();
            proc.BeginOutputReadLine();
            proc.BeginErrorReadLine();
            if (!proc.WaitForExit(30000))
            {
                try { proc.Kill(); } catch (Exception) { }
                try { proc.Dispose(); } catch (Exception) { }
                msg = "体检超时（30 s）";
                return false;
            }
            proc.WaitForExit();
            int code = proc.ExitCode;
            proc.Dispose();
            string outText, errText;
            lock (so) outText = so.ToString();
            lock (se) errText = se.ToString();
            if (code != 0)
            {
                string line = LastNonEmptyLine(errText);
                if (line.Length == 0) line = LastNonEmptyLine(outText);
                if (line.StartsWith("config error: ", StringComparison.Ordinal)) line = line.Substring(14);
                msg = line.Length > 0 ? line : ("退出码 " + code);
                return false;
            }
            var o = MiniJson.Parse(outText) as Dictionary<string, object>;
            if (o == null) { msg = "体检输出无法解析"; return false; }
            int rounds = JGetInt(o, "rounds", 0);
            int total = 0;
            var g = o.ContainsKey("groups") ? o["groups"] as Dictionary<string, object> : null;
            if (g != null)
                foreach (var kv in g)
                {
                    var go9 = kv.Value as Dictionary<string, object>;
                    if (go9 != null) total += JGetInt(go9, "count", 0);
                }
            msg = "体检通过 · " + total + " 人 · " + rounds + " 轮";
            return true;
        }
        catch (Exception exc)
        {
            try { proc.Dispose(); } catch (Exception) { }
            msg = "无法运行 python：" + exc.Message;
            return false;
        }
    }

    private bool PWriteBoth(string id, bool quiet, bool isSaveAs)
    {
        if (packTree == null || scriptTree == null) return false;
        if (string.IsNullOrEmpty(sandboxRepo))
        {
            ShowSandboxBanner(2, "未找到引擎目录——无法保存剧本包（请从仓库的 unity_viewer/Build 启动）", 10f);
            return false;
        }
        string oldId = packId;
        string title = packTree.S("title", "").Trim();
        if (title.Length == 0) packTree.Set("title", PNode.Str(id));
        if (isSaveAs)
        {
            packTree.Set("pack_id", PNode.Str(id));
            packTree.Set("script_file", PNode.Str("../" + id + ".json"));
            if (scriptTree.S("scenario", "") == oldId) scriptTree.Set("scenario", PNode.Str(id));
        }
        SyncPackLabels();
        string packJson = packTree.ToJson(true) + "\n";
        string scriptJson = scriptTree.ToJson(true) + "\n";
        try
        {
            File.WriteAllText(Path.Combine(sandboxRepo, "scenarios", "packs", id + ".json"), packJson, new UTF8Encoding(false));
            File.WriteAllText(Path.Combine(sandboxRepo, "scenarios", id + ".json"), scriptJson, new UTF8Encoding(false));
        }
        catch (Exception exc)
        {
            packLastSaveMsg = "写入失败：" + exc.Message;
            packLastSaveKind = 2;
            ShowSandboxBanner(2, "写入失败：" + exc.Message, 12f);
            QueuePackRebuild();
            return false;
        }
        if (isSaveAs)
        {
            packId = id;
            packFilePath = "scenarios/packs/" + id + ".json";
            scriptFilePath = "scenarios/" + id + ".json";
            packBuiltin = false;
            packSaveAsId = SuggestNewPackId(id);
        }
        packSavedPackJson = packTree.ToJson(true);
        packSavedScriptJson = scriptTree.ToJson(true);
        string cmsg;
        bool ok = PackCheck(id, out cmsg);
        string action = isSaveAs ? "已另存为新包「" : "已保存「";
        packLastSaveMsg = ok ? action + id + "」 · " + cmsg : "已保存到「" + id + "」，但体检未通过：" + cmsg;
        packLastSaveKind = ok ? 1 : 2;
        if (!quiet) ShowSandboxBanner(ok ? 1 : 2, packLastSaveMsg, ok ? 8f : 16f);
        else if (!ok) ShowSandboxBanner(2, packLastSaveMsg, 16f);
        QueuePackRebuild();
        return ok;
    }

    private void PSave(bool quiet)
    {
        if (packTree == null) return;
        if (packBuiltin)
        {
            if (!quiet) ShowSandboxBanner(2, "内置包只读：请先在右栏「另存为新包」起一个新名字", 10f);
            return;
        }
        PWriteBoth(packId, quiet, false);
    }

    private void PSaveAs()
    {
        if (packTree == null) return;
        CommitFocusedField();
        string id = (packSaveAsId ?? "").Trim();
        if (!IsValidPackId(id))
        {
            ShowSandboxBanner(2, "新包名只能用英文字母、数字、下划线和连字符（当前 “" + id + "”）", 8f);
            return;
        }
        if (id == packId)
        {
            if (packBuiltin) ShowSandboxBanner(2, "内置包只读：请换一个新名字再另存", 8f);
            else PWriteBoth(packId, false, false);
            return;
        }
        string pfull = Path.Combine(sandboxRepo, "scenarios", "packs", id + ".json");
        string sfull = Path.Combine(sandboxRepo, "scenarios", id + ".json");
        if (File.Exists(pfull) || File.Exists(sfull))
        {
            ShowSandboxBanner(2, "已存在同名剧本包「" + id + "」——换一个名字（「保存」可覆盖当前打开的包）", 12f);
            return;
        }
        PWriteBoth(id, false, true);
    }

    // ---- event editing --------------------------------------------------------------------

    private static string PRcptText(PNode e)
    {
        var r = e.Get("recipients");
        if (r == null) return "所有人";
        if (r.kind == PNode.KStr) return r.str == "all" ? "所有人" : r.str;
        if (r.kind == PNode.KArr)
        {
            var sb = new StringBuilder();
            for (int i = 0; i < r.arr.Count; i++)
            {
                if (i > 0) sb.Append(", ");
                var it = r.arr[i];
                if (it != null && it.kind == PNode.KStr) sb.Append(it.str);
            }
            return sb.Length > 0 ? sb.ToString() : "所有人";
        }
        return "所有人";
    }

    private static void PSetRecipients(PNode e, string raw)
    {
        string t = (raw ?? "").Trim();
        if (t.Length == 0 || t == "所有人" || string.Equals(t, "all", StringComparison.OrdinalIgnoreCase))
        {
            e.Set("recipients", PNode.Str("all"));
            return;
        }
        var a = PNode.Arr();
        foreach (var part in t.Split(new[] { ',', '，', ';', '；', ' ' }, StringSplitOptions.RemoveEmptyEntries))
        {
            string p = part.Trim();
            if (p.Length > 0) a.Add(PNode.Str(p));
        }
        if (a.Count == 0) e.Set("recipients", PNode.Str("all"));
        else e.Set("recipients", a);
    }

    private string PEventVia(PNode e)
    {
        if (e.Has("outlet_id")) return "出口 · " + PkOutletName(e.S("outlet_id", ""));
        if (!e.Has("sender")) return "平台动作";
        string snd = PersonShort(e.S("sender", "?"));
        string vis = e.S("visibility", "public") == "private" ? "私密" : "公开";
        string outTxt = snd + " · " + vis;
        var r = e.Get("recipients");
        if (r != null && r.kind == PNode.KArr && r.arr != null && r.arr.Count > 0) outTxt += " · 给 " + r.arr.Count + " 人";
        return outTxt;
    }

    private void PSetEventVia(PNode e, bool outlet)
    {
        bool isOutlet = e.Has("outlet_id");
        if (outlet == isOutlet) return;
        if (outlet)
        {
            e.RemoveKey("sender");
            string oid = "";
            var outs = packTree.Get("outlets");
            if (outs != null && outs.Count > 0 && outs.At(0) != null) oid = outs.At(0).S("outlet_id", "");
            if (!e.Has("outlet_id")) e.Set("outlet_id", PNode.Str(oid));
            e.Set("visibility", PNode.Str("media"));
            e.Set("channel", PNode.Str("media"));
            string k = e.S("kind", "");
            if (k == "comment" || k == "rumor" || k == "question" || k == "") e.Set("kind", PNode.Str("media"));
        }
        else
        {
            e.RemoveKey("outlet_id");
            if (!e.Has("sender")) e.Set("sender", PNode.Str(FirstAgentId()));
            if (e.S("visibility", "") == "media" || e.S("visibility", "") == "") e.Set("visibility", PNode.Str("public"));
            e.Set("channel", PNode.Str(e.S("visibility", "public") == "private" ? "private" : "public"));
            if (e.S("kind", "") == "media" || e.S("kind", "") == "") e.Set("kind", PNode.Str("comment"));
            if (!e.Has("recipients")) e.Set("recipients", PNode.Str("all"));
        }
        QueuePackRebuild();
    }

    private void PSetSdqc(PNode e, string v)
    {
        if (string.IsNullOrEmpty(v)) e.RemoveKey("sdqc");
        else e.Set("sdqc", PNode.Str(v));
        QueuePackRebuild();
    }

    private void PAddEvent()
    {
        if (scriptTree == null) return;
        var evs = scriptTree.Ensure("events", PNode.KArr);
        int maxN = 0;
        for (int i = 0; i < evs.Count; i++)
        {
            var x = evs.At(i);
            string id = x != null ? x.S("id", "") : "";
            if (id.Length > 1 && (id[0] == 'e' || id[0] == 'E'))
            {
                int j = 1, n = 0;
                bool ok = false;
                while (j < id.Length && char.IsDigit(id[j])) { n = n * 10 + (id[j] - '0'); j++; ok = true; }
                if (ok) maxN = Math.Max(maxN, n);
            }
        }
        string newId = "e" + (maxN + 1).ToString("00", CultureInfo.InvariantCulture) + "_new";
        int lastRound = 1, lastOrder = 1;
        var last = evs.Count > 0 ? evs.At(evs.Count - 1) : null;
        if (last != null)
        {
            lastRound = Mathf.Clamp(last.I("round", 1), 1, 60);
            lastOrder = last.I("order", 0) + 1;
        }
        var e = PNode.Obj();
        e.Set("id", PNode.Str(newId));
        e.Set("round", PNode.Int(lastRound));
        e.Set("order", PNode.Int(lastOrder));
        e.Set("sender", PNode.Str(FirstAgentId()));
        e.Set("visibility", PNode.Str("public"));
        e.Set("recipients", PNode.Str("all"));
        e.Set("kind", PNode.Str("comment"));
        e.Set("stance", PNode.Num(0.5));
        e.Set("credibility", PNode.Num(0.5));
        e.Set("channel", PNode.Str("public"));
        var cond = PNode.Arr();
        cond.Add(PNode.Str("none"));
        e.Set("conditions", cond);
        e.Set("text", PNode.Str(""));
        e.Set("sdqc", PNode.Str("Comment"));
        evs.Add(e);
        packSelEvent = evs.Count - 1;
        QueuePackRebuild();
    }

    // ---- 试跑 ----------------------------------------------------------------------------

    private void PStartRun()
    {
        if (sandboxProc != null)
        {
            ShowSandboxBanner(0, "沙盒运行中：" + sandboxJobLabel + " · 请等当前任务结束", 3f);
            return;
        }
        if (string.IsNullOrEmpty(sandboxRepo))
        {
            ShowSandboxBanner(2, "未找到引擎目录——试跑需从仓库的 unity_viewer/Build 启动", 12f);
            return;
        }
        if (packTree == null) return;
        CommitFocusedField();
        if (packBuiltin)
        {
            ShowSandboxBanner(2, "内置包只读：请先在右栏「另存为新包」起一个新名字，再试跑", 10f);
            return;
        }
        int seed, rounds;
        if (!int.TryParse((packRunSeedText ?? "").Trim(), NumberStyles.Integer, CultureInfo.InvariantCulture, out seed) || seed < 0 || seed > 999999)
        {
            ShowSandboxBanner(2, "随机种子需为 0–999999 的整数（当前 “" + (packRunSeedText ?? "") + "”）", 8f);
            return;
        }
        if (!int.TryParse((packRunRoundsText ?? "").Trim(), NumberStyles.Integer, CultureInfo.InvariantCulture, out rounds) || rounds < 1 || rounds > 60)
        {
            ShowSandboxBanner(2, "轮数需为 1–60 的整数（当前 “" + (packRunRoundsText ?? "") + "”）", 8f);
            return;
        }
        var argSb = new StringBuilder();
        argSb.Append("--base ").Append(packId).Append(" --set seed=").Append(seed.ToString(CultureInfo.InvariantCulture))
            .Append(" --set rounds=").Append(rounds.ToString(CultureInfo.InvariantCulture));
        var knobs = packTree.Get("knobs");
        if (knobs != null && knobs.kind == PNode.KObj)
        {
            for (int i = 0; i < knobs.keys.Count; i++)
            {
                string k = knobs.keys[i];
                var spec = knobs.vals[i];
                string raw;
                packRunKnobs.TryGetValue(k, out raw);
                raw = (raw ?? "").Trim();
                if (raw.Length == 0) continue;   // 空 = 用包里的默认（可空参数）
                string type = spec != null ? spec.S("type", "float") : "float";
                string label = spec != null ? spec.S("label", k) : k;
                double lo = PkBound(spec != null ? spec.S("min", "") : "", 0.0, rounds);
                double hi = PkBound(spec != null ? spec.S("max", "") : "", 1.0, rounds);
                if (type == "int")
                {
                    int iv;
                    if (!int.TryParse(raw, NumberStyles.Integer, CultureInfo.InvariantCulture, out iv))
                    {
                        ShowSandboxBanner(2, "参数「" + label + "」需为整数（当前 “" + raw + "”）", 8f);
                        return;
                    }
                    if (iv < lo || iv > hi)
                    {
                        ShowSandboxBanner(2, "参数「" + label + "」需在 " + ((int)lo).ToString(CultureInfo.InvariantCulture) + "–" + ((int)hi).ToString(CultureInfo.InvariantCulture) + " 之间（当前 " + iv.ToString(CultureInfo.InvariantCulture) + "）", 8f);
                        return;
                    }
                    argSb.Append(" --set ").Append(k).Append("=").Append(iv.ToString(CultureInfo.InvariantCulture));
                }
                else
                {
                    double fv;
                    if (!double.TryParse(raw, NumberStyles.Float, CultureInfo.InvariantCulture, out fv))
                    {
                        ShowSandboxBanner(2, "参数「" + label + "」需为 " + PkF(lo) + "–" + PkF(hi) + " 的小数（当前 “" + raw + "”）", 8f);
                        return;
                    }
                    if (fv < lo - 1e-9 || fv > hi + 1e-9)
                    {
                        ShowSandboxBanner(2, "参数「" + label + "」需在 " + PkF(lo) + "–" + PkF(hi) + " 之间（当前 " + PkF(fv) + "）", 8f);
                        return;
                    }
                    fv = Math.Max(lo, Math.Min(hi, fv));
                    argSb.Append(" --set ").Append(k).Append("=").Append(fv.ToString("0.####", CultureInfo.InvariantCulture));
                }
            }
        }
        if (PackIsDirty() && !PWriteBoth(packId, true, false)) return;
        string label2 = "剧本「" + PackTitle() + "」· 种子 " + seed.ToString(CultureInfo.InvariantCulture) + " · " + rounds.ToString(CultureInfo.InvariantCulture) + " 轮";
        StartSandboxProcessCore(label2, argSb.ToString(), false);
    }

    // ---- mode plumbing -------------------------------------------------------------------

    private void BuildPackRoot()
    {
        var go = new GameObject("PackRoot");
        go.transform.SetParent(canvas.transform, false);
        var rt = go.AddComponent<RectTransform>();
        rt.anchorMin = Vector2.zero; rt.anchorMax = Vector2.one; rt.offsetMin = Vector2.zero; rt.offsetMax = Vector2.zero;
        packRoot = go;
        go.SetActive(false);
    }

    private void OnEnterPackMode()
    {
        if (packTree == null)
        {
            string def = DefaultPackId();
            if (!string.IsNullOrEmpty(def) && LoadPackById(def)) return;
        }
        QueuePackRebuild();
    }

    private void QueuePackRebuild()
    {
        packPending = true;
        packPendingAt = Time.realtimeSinceStartup;
    }

    private void PumpPack()
    {
        if (!packPending || packRebuilding) return;
        if (Time.realtimeSinceStartup - packPendingAt < 0.08f) return;
        if (TypingInField()) return;
        RebuildPackRoot();
    }

    private void RebuildPackRoot()
    {
        if (packRoot == null) return;
        if (!packRebuilding) CommitFocusedField();
        packRebuilding = true;
        packPending = false;
        eHits.Clear();
        eSliders.Clear();
        eChipImgs.Clear();
        eChipTexts.Clear();
        eInputs.Clear();
        packStatusText = null;
        packSaveNoteText = null;
        var t = packRoot.transform;
        for (int i = t.childCount - 1; i >= 0; i--) Destroy(t.GetChild(i).gameObject);
        if (packTree == null || scriptTree == null)
        {
            string def = DefaultPackId();
            if (!string.IsNullOrEmpty(def)) LoadPackById(def);
            if (packTree == null || scriptTree == null)
            {
                TextAtTL(t, "P_none", "没有可编辑的剧本包：未在仓库内找到剧本包文件（请从仓库的 unity_viewer/Build 启动）", 18, MutedInk, TextAnchor.MiddleCenter, 105f, 480f, 1710f, 40f);
                packRebuilding = false;
                RefreshPackStatus();
                return;
            }
        }
        BuildPackLeft(t);
        BuildPackMid(t);
        BuildPackRight(t);
        packPending = false;
        packRebuilding = false;
        RefreshPackStatus();
    }

    // ---- widgets reusing the editor's input plumbing ---------------------------------------

    private InputField PIntInput(Transform pt, string name, string value, float x, float y, float w, Action<int> set)
    {
        return EInput(pt, name, value, x, y, w, 28f, 13, false, null, v =>
        {
            int n;
            if (int.TryParse(v.Trim(), NumberStyles.Integer, CultureInfo.InvariantCulture, out n)) set(n);
            QueuePackRebuild();
        }, 8);
    }

    private InputField PFloatInput(Transform pt, string name, string value, float x, float y, float w, Action<double> set)
    {
        return EInput(pt, name, value, x, y, w, 28f, 13, false, null, v =>
        {
            double d;
            if (double.TryParse(v.Trim(), NumberStyles.Float, CultureInfo.InvariantCulture, out d)) set(d);
            QueuePackRebuild();
        }, 8);
    }

    // ---- left column: the pack (groups / outlets / copy) -----------------------------------

    private void BuildPackLeft(Transform root)
    {
        var panel = ECard(root, "PackLeft", Parchment, PkLeftX, PkTop, PkLeftW, PkH);
        var pt = panel.transform;
        TextAtTL(pt, "Title", "剧本包", 19, Ink, TextAnchor.MiddleLeft, 14f, 8f, 240f, 26f);
        var sub = TextAtTL(pt, "Sub", "第 " + packTree.I("pack_version", 1).ToString(CultureInfo.InvariantCulture) + " 版", 12, MutedInk, TextAnchor.MiddleRight, 250f, 12f, 408f, 20f);
        sub.horizontalOverflow = HorizontalWrapMode.Overflow;

        // pack chips
        TextAtTL(pt, "SelL", "选择包", 13, MutedInk, TextAnchor.MiddleLeft, 14f, 46f, 52f, 26f);
        float cx = 70f;
        var ids = ScanPackIds();
        int shown = 0;
        for (int i = 0; i < ids.Count; i++)
        {
            string id = ids[i];
            string ptitle = PackTitleOf(id);
            if (string.IsNullOrEmpty(ptitle)) ptitle = id;
            float w = Mathf.Clamp(TextWidth(ptitle, 13) + 20f, 72f, 180f);
            if (cx + w > 658f) break;
            string pid = id;
            ChipEx(pt, "P_pack_" + id, ptitle, cx, 46f, w, 26f, () =>
            {
                if (pid != packId) { CommitFocusedField(); LoadPackById(pid); }
            }, FitChipFont(ptitle, w, 13, 10), id == packId, GoldActive, Parchment, Color.white, Ink);
            cx += w + 4f;
            shown++;
        }
        if (ids.Count > shown)
        {
            var more = TextAtTL(pt, "P_more", "+" + (ids.Count - shown), 12, MutedInk, TextAnchor.MiddleLeft, cx, 49f, 40f, 22f);
            more.horizontalOverflow = HorizontalWrapMode.Overflow;
        }

        // title
        TextAtTL(pt, "TL", "标题", 13, Ink, TextAnchor.MiddleLeft, 14f, 82f, 40f, 26f);
        EInput(pt, "P_title", packTree.S("title", ""), 56f, 82f, 356f, 28f, 14, false, v =>
        {
            packTree.Set("title", PNode.Str(v));
            RefreshPackStatus();
        }, null, 60);

        // groups
        var groups = packTree.Get("groups");
        int gn = groups != null ? groups.Count : 0;
        float y = 124f;
        TextAtTL(pt, "gh0", "组", 12, MutedInk, TextAnchor.MiddleLeft, 10f, y, 20f, 18f);
        TextAtTL(pt, "gh1", "组名", 12, MutedInk, TextAnchor.MiddleLeft, 34f, y, 100f, 18f);
        TextAtTL(pt, "gh2", "人数", 12, MutedInk, TextAnchor.MiddleLeft, 150f, y, 40f, 18f);
        TextAtTL(pt, "gh3", "初值", 12, MutedInk, TextAnchor.MiddleLeft, 196f, y, 46f, 18f);
        TextAtTL(pt, "gh4", "触达", 12, MutedInk, TextAnchor.MiddleLeft, 248f, y, 42f, 18f);
        TextAtTL(pt, "gh5", "可信", 12, MutedInk, TextAnchor.MiddleLeft, 296f, y, 42f, 18f);
        TextAtTL(pt, "gh6", "发声", 12, MutedInk, TextAnchor.MiddleLeft, 344f, y, 42f, 18f);
        TextAtTL(pt, "gh7", "角色", 12, MutedInk, TextAnchor.MiddleLeft, 398f, y, 120f, 18f);
        int total = 0;
        for (int i = 0; i < gn; i++)
        {
            var g0 = groups.At(i);
            if (g0 != null) total += g0.I("count", 0);
        }
        var tot = TextAtTL(pt, "P_total", "组人数 " + total.ToString(CultureInfo.InvariantCulture) + " · 试跑 " + (total * 2).ToString(CultureInfo.InvariantCulture) + " 人", 12, total * 2 > 200 ? EdWarn : MutedInk, TextAnchor.MiddleRight, 440f, y, 220f, 18f);
        tot.horizontalOverflow = HorizontalWrapMode.Overflow;
        y += 20f;
        for (int i = 0; i < gn; i++)
        {
            var g = groups.At(i);
            if (g == null || g.kind != PNode.KObj) continue;
            TextAtTL(pt, "g" + i, g.S("group_id", "?"), 15, Ink, TextAnchor.MiddleLeft, 10f, y, 22f, 28f);
            EInput(pt, "P_g" + i + "_label", g.S("label", ""), 34f, y, 110f, 28f, 13, false, v =>
            {
                g.Set("label", PNode.Str(v));
                RefreshPackStatus();
            }, null, 24);
            PIntInput(pt, "P_g" + i + "_count", g.S("count", "1"), 150f, y, 42f, v => { g.Set("count", PNode.Int(Mathf.Clamp(v, 1, 60))); RefreshPackStatus(); });
            PFloatInput(pt, "P_g" + i + "_belief", PkF(g.N("initial_belief", 0.2)), 196f, y, 44f, v => { g.Set("initial_belief", PNode.Num(Clamp01(v))); RefreshPackStatus(); });
            PFloatInput(pt, "P_g" + i + "_reach", PkF(g.N("reach", 0.3)), 244f, y, 44f, v => { g.Set("reach", PNode.Num(Clamp01(v))); RefreshPackStatus(); });
            PFloatInput(pt, "P_g" + i + "_cred", PkF(g.N("credibility", 0.5)), 292f, y, 44f, v => { g.Set("credibility", PNode.Num(Clamp01(v))); RefreshPackStatus(); });
            PFloatInput(pt, "P_g" + i + "_voice", PkF(g.N("voice", 0.5)), 340f, y, 44f, v => { g.Set("voice", PNode.Num(Clamp01(v))); RefreshPackStatus(); });
            string roleTxt = PkRoleLabel(g.S("role", ""));
            bool inst = g.Has("institution") && g.S("institution", "") == "true";
            var rt9 = TextAtTL(pt, "gr" + i, roleTxt + (inst ? " · 机构" : ""), 12, MutedInk, TextAnchor.MiddleLeft, 394f, y + 4f, 260f, 22f);
            rt9.horizontalOverflow = HorizontalWrapMode.Overflow;
            y += 34f;
        }
        y += 4f;

        // outlets
        var outs = packTree.Get("outlets");
        int on = outs != null ? outs.Count : 0;
        TextAtTL(pt, "oh0", "类型", 12, MutedInk, TextAnchor.MiddleLeft, 10f, y, 70f, 18f);
        TextAtTL(pt, "oh1", "名称", 12, MutedInk, TextAnchor.MiddleLeft, 84f, y, 104f, 18f);
        TextAtTL(pt, "oh3", "触达", 12, MutedInk, TextAnchor.MiddleLeft, 204f, y, 42f, 18f);
        TextAtTL(pt, "oh4", "可信", 12, MutedInk, TextAnchor.MiddleLeft, 250f, y, 42f, 18f);
        y += 20f;
        for (int i = 0; i < on; i++)
        {
            var o = outs.At(i);
            if (o == null || o.kind != PNode.KObj) continue;
            var ok9 = TextAtTL(pt, "ok" + i, PkOutletKindLabel(o.S("kind", "")), 13, Ink, TextAnchor.MiddleLeft, 10f, y + 4f, 70f, 22f);
            ok9.horizontalOverflow = HorizontalWrapMode.Overflow;
            EInput(pt, "P_o" + i + "_label", o.S("label", ""), 84f, y, 110f, 28f, 13, false, v =>
            {
                o.Set("label", PNode.Str(v));
                RefreshPackStatus();
            }, null, 24);
            PFloatInput(pt, "P_o" + i + "_reach", PkF(o.N("reach", 0.5)), 202f, y, 42f, v => { o.Set("reach", PNode.Num(Clamp01(v))); RefreshPackStatus(); });
            PFloatInput(pt, "P_o" + i + "_cred", PkF(o.N("credibility", 0.5)), 248f, y, 42f, v => { o.Set("credibility", PNode.Num(Clamp01(v))); RefreshPackStatus(); });
            y += 34f;
        }
        y += 4f;

        // copy templates + forward text
        TextAtTL(pt, "ch", "模板台词（表达立场时的默认句）与私下转发句", 12, MutedInk, TextAnchor.MiddleLeft, 10f, y, 650f, 18f);
        y += 22f;
        string[] sdqcKeys = { "Support", "Deny", "Query", "Comment" };
        for (int i = 0; i < sdqcKeys.Length; i++)
        {
            string k = sdqcKeys[i];
            TextAtTL(pt, "cl_" + k, SdqcLabel(k), 12, Ink, TextAnchor.MiddleLeft, 10f, y, 64f, 28f);
            EInput(pt, "P_tpl_" + k, PEnsurePath(packTree, "copy", "templates").S(k, ""), 78f, y, 582f, 28f, 13, false, v =>
            {
                PEnsurePath(packTree, "copy", "templates").Set(k, PNode.Str(v));
                RefreshPackStatus();
            }, null, 160);
            y += 32f;
        }
        TextAtTL(pt, "cl_fwd", "转发", 12, Ink, TextAnchor.MiddleLeft, 10f, y, 64f, 28f);
        EInput(pt, "P_fwd", PEnsurePath(packTree, "copy").S("forward_text", ""), 78f, y, 582f, 28f, 13, false, v =>
        {
            PEnsurePath(packTree, "copy").Set("forward_text", PNode.Str(v));
            RefreshPackStatus();
        }, null, 160);
        y += 36f;

        // notes
        if (y < 744f)
        {
            string behTxt = "行为规则：未定义";
            var beh = packTree.Get("behavior");
            if (beh != null && beh.kind == PNode.KObj)
            {
                string blocks = "";
                var bl = beh.Get("blocks");
                if (bl != null && bl.kind == PNode.KArr)
                {
                    for (int i = 0; i < bl.Count; i++)
                    {
                        var it = bl.At(i);
                        if (it == null || it.kind != PNode.KStr) continue;
                        string bl9 = it.str == "publish" ? "不再公开发言" : (it.str == "forward" ? "不再转告他人" : it.str);
                        blocks += (blocks.Length > 0 ? "、" : "") + bl9;
                    }
                }
                behTxt = "行为规则：" + PkRoleLabel(beh.S("role", "")) + " 触发后转为「" + PkBehaviorLabel(beh.S("triggered", "")) + "」" + (blocks.Length > 0 ? "，" + blocks : "");
            }
            var n1 = TextAtTL(pt, "Note1", behTxt, 12, MutedInk, TextAnchor.MiddleLeft, 12f, y, 648f, 20f);
            n1.horizontalOverflow = HorizontalWrapMode.Overflow;
            y += 24f;
            var knobs = packTree.Get("knobs");
            var ksb = new StringBuilder();
            if (knobs != null && knobs.kind == PNode.KObj)
            {
                for (int i = 0; i < knobs.keys.Count; i++)
                {
                    var spec = knobs.vals[i];
                    string lb = spec != null ? spec.S("label", knobs.keys[i]) : knobs.keys[i];
                    if (ksb.Length > 0) ksb.Append(" · ");
                    ksb.Append(lb);
                    var dv = spec != null ? spec.Get("default") : null;
                    ksb.Append(" 默认 ").Append(dv == null || dv.kind == PNode.KNull ? "空" : (dv.kind == PNode.KNum ? PNode.SerNum(dv) : (dv.kind == PNode.KStr ? dv.str : "?")));
                }
            }
            if (ksb.Length > 0)
            {
                var n2 = TextAtTL(pt, "Note2", "可调参数（试跑时在右栏填值）：" + ksb, 12, MutedInk, TextAnchor.UpperLeft, 12f, y, 648f, 38f);
                n2.lineSpacing = 1.05f;
                y += 42f;
            }
            if (y < 744f)
            {
                var n3 = TextAtTL(pt, "Note3", "保存时会自动同步各组与角色的显示名；其余设定（信任、初始情绪、颜色、隐私顾虑、发声倾向、点火条件、导演脚本、数据流、事件覆盖）原样保留，不在此页编辑。", 12, MutedInk, TextAnchor.UpperLeft, 12f, y, 648f, 40f);
                n3.lineSpacing = 1.05f;
            }
        }
    }

    // ---- middle column: the fact script (event table) --------------------------------------

    private void BuildPackMid(Transform root)
    {
        var panel = ECard(root, "PackMid", Parchment, PkMidX, PkTop, PkMidW, PkH);
        var pt = panel.transform;
        TextAtTL(pt, "Title", "事实脚本", 19, Ink, TextAnchor.MiddleLeft, 14f, 8f, 260f, 26f);
        var evs = scriptTree.Ensure("events", PNode.KArr);
        var sub = TextAtTL(pt, "Sub", "共 " + evs.Count + " 个事件", 12, MutedInk, TextAnchor.MiddleRight, 250f, 12f, 296f, 20f);
        sub.horizontalOverflow = HorizontalWrapMode.Overflow;
        MakeChip(pt, "P_addEvent", "+ 事件", 14f, 44f, 92f, 30f, PAddEvent, 14);
        var hint = TextAtTL(pt, "Hint", "按文件顺序显示前 5 条 · 点卡片编辑下方详情", 12, MutedInk, TextAnchor.MiddleLeft, 116f, 48f, 430f, 22f);
        hint.horizontalOverflow = HorizontalWrapMode.Overflow;

        if (packSelEvent < 0 || packSelEvent >= evs.Count) packSelEvent = evs.Count > 0 ? 0 : -1;
        int shown = Mathf.Min(5, evs.Count);
        for (int k = 0; k < shown; k++)
        {
            var e = evs.At(k);
            if (e == null || e.kind != PNode.KObj) continue;
            float y = 84f + k * 48f;
            bool sel = k == packSelEvent;
            var card = PanelAtTL(pt, "card" + k, sel ? CellSelected : RowPaper, 14f, y, 532f, 44f);
            var ce = card.AddComponent<Outline>();
            ce.effectColor = Brown; ce.effectDistance = new Vector2(1.5f, -1.5f); ce.useGraphicAlpha = true;
            ce.enabled = sel;
            int idx = k;
            EHitAdd((RectTransform)card.transform, () =>
            {
                if (packSelEvent != idx) { packSelEvent = idx; QueuePackRebuild(); }
            });
            var t1 = TextAtTL(card.transform, "l1", "第 " + e.I("round", 1).ToString(CultureInfo.InvariantCulture) + " 轮 · " + PkEventLabel(e), 13, Ink, TextAnchor.MiddleLeft, 10f, 2f, 300f, 20f);
            t1.horizontalOverflow = HorizontalWrapMode.Overflow;
            var t3 = TextAtTL(card.transform, "l3", PEventVia(e), 11, MutedInk, TextAnchor.MiddleRight, 310f, 3f, 212f, 20f);
            t3.horizontalOverflow = HorizontalWrapMode.Overflow;
            var t2 = TextAtTL(card.transform, "l2", PkPreview(e.S("text", "")), 12, MutedInk, TextAnchor.MiddleLeft, 10f, 22f, 512f, 18f);
            t2.horizontalOverflow = HorizontalWrapMode.Overflow;
        }
        if (evs.Count > 5)
            TextAtTL(pt, "More", "… 共 " + evs.Count + " 条，仅显示前 5 条（按脚本里的先后顺序）", 12, MutedInk, TextAnchor.MiddleLeft, 16f, 84f + 5 * 48f + 2f, 528f, 18f);
        float dy = 84f + 5 * 48f + 18f;
        var d = PanelAtTL(pt, "EvDetail", TileBg, 14f, dy, 532f, PkH - dy - 12f);
        if (packSelEvent < 0 || packSelEvent >= evs.Count)
        {
            var hint2 = TextAtTL(d.transform, "NoSel", "选中上方一条事件卡片，在这里编辑它的轮次、发送方式、类别、表态、立场、可信度与正文。\n「+ 事件」在脚本末尾新增一条（默认第 1 轮 · 第一组第一人 · 公开 · 评论），改完记得在右栏「另存为新包」保存。", 13, MutedInk, TextAnchor.UpperLeft, 14f, 10f, 504f, 120f);
            hint2.lineSpacing = 1.15f;
            return;
        }
        BuildEventDetail(d.transform, evs.At(packSelEvent));
    }

    private void BuildEventDetail(Transform d, PNode e)
    {
        string eid = e.S("id", "?");
        bool isOutlet = e.Has("outlet_id");
        var h = TextAtTL(d, "h", PkEventLabel(e) + " · 第 " + e.I("round", 1).ToString(CultureInfo.InvariantCulture) + " 轮 · " + (isOutlet ? "出口发布" : "个体消息"), 15, Ink, TextAnchor.MiddleLeft, 12f, 4f, 410f, 24f);
        h.horizontalOverflow = HorizontalWrapMode.Overflow;
        MakeChip(d, "P_delEvent", "删除此事件", 432f, 4f, 90f, 26f, () =>
        {
            var evs = scriptTree.Ensure("events", PNode.KArr);
            if (packSelEvent >= 0 && packSelEvent < evs.Count) evs.RemoveAt(packSelEvent);
            if (packSelEvent >= evs.Count) packSelEvent = evs.Count - 1;
            QueuePackRebuild();
        }, 12);

        TextAtTL(d, "l_r", "轮次", 12, Ink, TextAnchor.MiddleLeft, 12f, 38f, 32f, 26f);
        PIntInput(d, "P_ev_round", e.I("round", 1).ToString(CultureInfo.InvariantCulture), 46f, 38f, 42f, v => e.Set("round", PNode.Int(Mathf.Clamp(v, 1, 60))));
        TextAtTL(d, "l_o", "顺序", 12, Ink, TextAnchor.MiddleLeft, 100f, 38f, 32f, 26f);
        PIntInput(d, "P_ev_order", e.I("order", 1).ToString(CultureInfo.InvariantCulture), 134f, 38f, 42f, v => e.Set("order", PNode.Int(Mathf.Clamp(v, 0, 999))));
        TextAtTL(d, "l_id", "编号", 12, Ink, TextAnchor.MiddleLeft, 186f, 38f, 26f, 26f);
        EInput(d, "P_ev_id", eid, 212f, 38f, 308f, 26f, 13, false, v =>
        {
            string t = v.Trim();
            if (t.Length > 0) e.Set("id", PNode.Str(t));
            RefreshPackStatus();
        }, null, 40);

        TextAtTL(d, "l_via", "发送", 12, Ink, TextAnchor.MiddleLeft, 12f, 72f, 32f, 26f);
        ChipEx(d, "P_via_agent", "个体", 46f, 72f, 62f, 26f, () => PSetEventVia(e, false), 12, !isOutlet, GoldActive, Parchment, Color.white, Ink);
        ChipEx(d, "P_via_outlet", "出口", 112f, 72f, 62f, 26f, () => PSetEventVia(e, true), 12, isOutlet, GoldActive, Parchment, Color.white, Ink);
        if (isOutlet)
        {
            var outs = packTree.Get("outlets");
            float ox = 184f;
            string cur = e.S("outlet_id", "");
            int on = outs != null ? outs.Count : 0;
            for (int i = 0; i < on; i++)
            {
                var o = outs.At(i);
                if (o == null) continue;
                string oid = o.S("outlet_id", "");
                string otext = o.S("label", "");
                if (string.IsNullOrEmpty(otext)) otext = oid;
                float w = Mathf.Clamp(TextWidth(otext, 12) + 18f, 72f, 160f);
                if (ox + w > 522f) break;
                ChipEx(d, "P_outlet_" + oid, otext, ox, 72f, w, 26f, () =>
                {
                    e.Set("outlet_id", PNode.Str(oid));
                    QueuePackRebuild();
                }, FitChipFont(otext, w, 12, 9), cur == oid, GoldActive, Parchment, Color.white, Ink);
                ox += w + 4f;
            }
        }
        else
        {
            TextAtTL(d, "l_snd", "发送者", 12, Ink, TextAnchor.MiddleLeft, 184f, 72f, 46f, 26f);
            EInput(d, "P_ev_sender", e.S("sender", "A-1"), 232f, 72f, 70f, 26f, 13, false, v =>
            {
                string t = v.Trim();
                if (t.Length > 0) e.Set("sender", PNode.Str(t));
                RefreshPackStatus();
            }, null, 16);
            var sndHint = TextAtTL(d, "sndHint", "按「组字母-编号」填，如 A-1", 11, MutedInk, TextAnchor.MiddleLeft, 308f, 74f, 200f, 22f);
            sndHint.horizontalOverflow = HorizontalWrapMode.Overflow;
        }

        if (!isOutlet)
        {
            TextAtTL(d, "l_vis", "可见性", 12, Ink, TextAnchor.MiddleLeft, 12f, 106f, 42f, 26f);
            string vis = e.S("visibility", "public");
            ChipEx(d, "P_vis_public", "公开", 58f, 106f, 62f, 26f, () =>
            {
                e.Set("visibility", PNode.Str("public"));
                e.Set("channel", PNode.Str("public"));
                QueuePackRebuild();
            }, 12, vis == "public", GoldActive, Parchment, Color.white, Ink);
            ChipEx(d, "P_vis_private", "私密", 124f, 106f, 62f, 26f, () =>
            {
                e.Set("visibility", PNode.Str("private"));
                e.Set("channel", PNode.Str("private"));
                QueuePackRebuild();
            }, 12, vis == "private", GoldActive, Parchment, Color.white, Ink);
            TextAtTL(d, "l_rcpt", "收件人", 12, Ink, TextAnchor.MiddleLeft, 196f, 106f, 44f, 26f);
            EInput(d, "P_ev_rcpt", PRcptText(e), 244f, 106f, 276f, 26f, 13, false, v =>
            {
                PSetRecipients(e, v);
                RefreshPackStatus();
            }, null, 120);
        }
        else
        {
            var note = TextAtTL(d, "outNote", "出口发布：按出口的触达和可信度投递给所有人，收件人、可见性不生效", 12, MutedInk, TextAnchor.MiddleLeft, 12f, 106f, 510f, 26f);
            note.horizontalOverflow = HorizontalWrapMode.Overflow;
        }

        TextAtTL(d, "l_kind", "类别", 12, Ink, TextAnchor.MiddleLeft, 12f, 140f, 30f, 26f);
        MakeChip(d, "P_kindPrev", "◀", 44f, 140f, 24f, 26f, () => PkCycleKind(e, -1), 11);
        var kt = TextAtTL(d, "P_kindText", KindLabel(e.S("kind", "comment")), 12, Ink, TextAnchor.MiddleCenter, 70f, 140f, 100f, 26f);
        kt.horizontalOverflow = HorizontalWrapMode.Overflow;
        MakeChip(d, "P_kindNext", "▶", 172f, 140f, 24f, 26f, () => PkCycleKind(e, 1), 11);
        TextAtTL(d, "l_sdqc", "表态", 12, Ink, TextAnchor.MiddleLeft, 204f, 140f, 32f, 26f);
        string[] sdqcV = { "", "Support", "Deny", "Query", "Comment" };
        string curSdqc = e.S("sdqc", "");
        for (int k = 0; k < sdqcV.Length; k++)
        {
            string v = sdqcV[k];
            string nm = "P_sdqc_" + (v == "" ? "none" : v);
            string lb = v == "" ? "无" : SdqcLabel(v);
            ChipEx(d, nm, lb, 240f + k * 54f, 140f, 50f, 26f, () => PSetSdqc(e, v), 11, curSdqc == v, GoldActive, Parchment, Color.white, Ink);
        }

        TextAtTL(d, "l_st", "立场", 12, Ink, TextAnchor.MiddleLeft, 12f, 174f, 76f, 26f);
        PFloatInput(d, "P_ev_stance", PkF(e.N("stance", 0)), 92f, 174f, 52f, v => { e.Set("stance", PNode.Num(Clamp01(v))); RefreshPackStatus(); });
        TextAtTL(d, "l_cr", "可信度", 12, Ink, TextAnchor.MiddleLeft, 156f, 174f, 80f, 26f);
        PFloatInput(d, "P_ev_cred", PkF(e.N("credibility", 0.5)), 240f, 174f, 52f, v => { e.Set("credibility", PNode.Num(Clamp01(v))); RefreshPackStatus(); });
        var n2 = TextAtTL(d, "l_n2", "0 = 辟谣倾向 · 1 = 传谣倾向", 11, MutedInk, TextAnchor.MiddleLeft, 302f, 176f, 220f, 22f);
        n2.horizontalOverflow = HorizontalWrapMode.Overflow;

        TextAtTL(d, "l_txt", "正文", 12, Ink, TextAnchor.MiddleLeft, 12f, 206f, 120f, 20f);
        EInput(d, "P_ev_text", e.S("text", ""), 12f, 228f, 508f, 84f, 13, true, v =>
        {
            e.Set("text", PNode.Str(v));
            RefreshPackStatus();
        }, null, 240);

        string extraTxt = "无附加动作。";
        if (e.Has("behavior")) extraTxt = "附带行为：触发后「" + PkBehaviorLabel(e.S("behavior", "")) + "」。";
        else if (e.Has("action")) extraTxt = "附带动作：" + PkActionLabel(e.S("action", "")) + "。";
        var n3 = TextAtTL(d, "evNote", "触发方式固定为无条件；公开 / 私密自动决定发布渠道。" + extraTxt + "删除被数据流引用的源事件后，该重复流不再出声（不报错）；发送者 / 收件人须是已有的人物（组字母-序号）。", 11, MutedInk, TextAnchor.UpperLeft, 12f, 318f, 508f, 44f);
        n3.lineSpacing = 1.05f;
    }

    // ---- right column: save + check + 试跑 --------------------------------------------------

    private void BuildPackRight(Transform root)
    {
        var panel = ECard(root, "PackRight", Parchment, PkRightX, PkTop, PkRightW, PkH);
        var pt = panel.transform;
        TextAtTL(pt, "Title", "保存与试跑", 19, Ink, TextAnchor.MiddleLeft, 14f, 8f, 200f, 26f);

        packStatusText = TextAtTL(pt, "P_status", "", 13, MutedInk, TextAnchor.MiddleLeft, 14f, 44f, 428f, 22f);
        packStatusText.horizontalOverflow = HorizontalWrapMode.Overflow;
        var f1 = TextAtTL(pt, "P_f1", "当前包：" + PackTitle() + (packBuiltin ? "（内置）" : "（自建）"), 12, MutedInk, TextAnchor.MiddleLeft, 14f, 70f, 428f, 20f);
        f1.horizontalOverflow = HorizontalWrapMode.Overflow;
        var f2 = TextAtTL(pt, "P_f2", "事实脚本：共 " + (scriptTree.Get("events") != null ? scriptTree.Get("events").Count : 0) + " 个事件", 12, MutedInk, TextAnchor.MiddleLeft, 14f, 90f, 428f, 20f);
        f2.horizontalOverflow = HorizontalWrapMode.Overflow;
        var gs = packTree.Get("groups");
        var outs = packTree.Get("outlets");
        var evs = scriptTree.Get("events");
        var knobs = packTree.Get("knobs");
        var f3 = TextAtTL(pt, "P_f3", "内容 组 " + (gs != null ? gs.Count : 0) + " · 出口 " + (outs != null ? outs.Count : 0) + " · 事件 " + (evs != null ? evs.Count : 0) + " · 可调参数 " + (knobs != null && knobs.kind == PNode.KObj ? knobs.keys.Count : 0), 12, MutedInk, TextAnchor.MiddleLeft, 14f, 110f, 428f, 20f);
        f3.horizontalOverflow = HorizontalWrapMode.Overflow;

        TextAtTL(pt, "SecSave", "另存为 / 保存", 15, Ink, TextAnchor.MiddleLeft, 14f, 142f, 200f, 24f);
        TextAtTL(pt, "l_sid", "新包名", 12, Ink, TextAnchor.MiddleLeft, 14f, 174f, 60f, 26f);
        EInput(pt, "P_saveId", packSaveAsId, 76f, 174f, 196f, 28f, 13, false, v => { packSaveAsId = v; }, null, 32);
        MakeChip(pt, "P_saveAs", "另存为新包", 280f, 174f, 140f, 28f, PSaveAs, 13);
        MakeChip(pt, "P_save", "保存", 14f, 208f, 96f, 28f, () => PSave(false), 13);
        var sh = TextAtTL(pt, "P_saveHint", packBuiltin ? "内置包只读——先另存为新名，之后「保存」可覆盖新包" : "覆盖当前的剧本包与事实脚本", 12, MutedInk, TextAnchor.MiddleLeft, 116f, 211f, 332f, 22f);
        sh.horizontalOverflow = HorizontalWrapMode.Overflow;
        if (!string.IsNullOrEmpty(packLastSaveMsg))
        {
            packSaveNoteText = TextAtTL(pt, "P_saveNote", packLastSaveMsg, 12, packLastSaveKind == 2 ? EdWarn : (packLastSaveKind == 1 ? PkOkColor : MutedInk), TextAnchor.UpperLeft, 14f, 242f, 428f, 34f);
            packSaveNoteText.lineSpacing = 1.0f;
        }

        TextAtTL(pt, "SecRun", "试跑", 15, Ink, TextAnchor.MiddleLeft, 14f, 284f, 300f, 24f);
        TextAtTL(pt, "l_seed", "随机种子", 12, Ink, TextAnchor.MiddleLeft, 14f, 316f, 48f, 26f);
        EInput(pt, "P_runSeed", packRunSeedText, 64f, 316f, 52f, 28f, 13, false, v => { packRunSeedText = v; }, null, 8);
        TextAtTL(pt, "l_rounds", "轮数", 12, Ink, TextAnchor.MiddleLeft, 122f, 316f, 26f, 26f);
        EInput(pt, "P_runRounds", packRunRoundsText, 150f, 316f, 42f, 28f, 13, false, v => { packRunRoundsText = v; }, null, 4);
        var rn = TextAtTL(pt, "runHint", "1–60 轮 · 12 轮约 20 s", 12, MutedInk, TextAnchor.MiddleLeft, 198f, 319f, 240f, 22f);
        rn.horizontalOverflow = HorizontalWrapMode.Overflow;

        float ky = 354f;
        if (knobs != null && knobs.kind == PNode.KObj)
        {
            TextAtTL(pt, "l_knobs", "可调参数（留空 = 用包里的默认）", 12, MutedInk, TextAnchor.MiddleLeft, 14f, ky, 320f, 20f);
            ky += 22f;
            for (int i = 0; i < knobs.keys.Count; i++)
            {
                string k = knobs.keys[i];
                var spec = knobs.vals[i];
                string label = spec != null && spec.kind == PNode.KObj ? spec.S("label", k) : k;
                string val;
                if (!packRunKnobs.TryGetValue(k, out val)) val = "";
                var lb = TextAtTL(pt, "P_kl_" + k, label, 13, Ink, TextAnchor.MiddleLeft, 14f, ky, 170f, 28f);
                lb.horizontalOverflow = HorizontalWrapMode.Overflow;
                EInput(pt, "P_knob_" + k, val, 188f, ky, 64f, 28f, 13, false, v => { packRunKnobs[k] = v; }, null, 12);
                var kh = TextAtTL(pt, "P_kh_" + k, PkKnobHint(spec), 11, MutedInk, TextAnchor.MiddleLeft, 258f, ky + 3f, 190f, 22f);
                kh.horizontalOverflow = HorizontalWrapMode.Overflow;
                ky += 34f;
            }
        }
        ky += 8f;
        MakeChip(pt, "P_run", "试跑此剧本包（后台运行 · 完成后进入页签）", 14f, ky, 428f, 36f, PStartRun, 15);
        ky += 44f;
        var rnote = TextAtTL(pt, "P_runNote", "试跑前会自动保存改动；完成后顶部横幅提示，页签末尾出现新场景，点「回放 / 观测 / 导演」查看。", 12, MutedInk, TextAnchor.UpperLeft, 14f, ky, 428f, 50f);
        rnote.lineSpacing = 1.05f;
    }

    // ---- smoke (--pack-smoke) -------------------------------------------------------------

    private void CleanupSmokeArtifacts(string id)
    {
        if (string.IsNullOrEmpty(sandboxRepo)) return;
        try { string f = Path.Combine(sandboxRepo, "scenarios", "packs", id + ".json"); if (File.Exists(f)) File.Delete(f); } catch (Exception) { }
        try { string f = Path.Combine(sandboxRepo, "scenarios", id + ".json"); if (File.Exists(f)) File.Delete(f); } catch (Exception) { }
        try { string f = Path.Combine(sandboxRepo, "runs", "sandbox", "scenario_custom_" + id + "_s0.json"); if (File.Exists(f)) File.Delete(f); } catch (Exception) { }
    }

    private IEnumerator PkWait()
    {
        yield return new WaitForSecondsRealtime(0.22f);
        yield return null;
        yield return null;
    }

    // --pack-smoke: drives the real step-5 pack editor once on example_rumor (builtin read-only
    // refusal → edits → 另存为 smoke_pack → 体检 → 试跑 12 rounds → new tab → knob range error →
    // save-as name conflict), captures stills into capture_pack/ plus pk_summary.txt and removes
    // the temporary pack/script/sandbox files again.
    private IEnumerator PackSmokeRoutine()
    {
        var dir = Path.Combine(Application.dataPath, "..", "capture_pack");
        if (Directory.Exists(dir)) Directory.Delete(dir, true);
        Directory.CreateDirectory(dir);
        var rep = new StringBuilder();
        string tmpId = "smoke_pack";
        rep.AppendLine("repo=" + (sandboxRepo ?? "null"));
        rep.AppendLine("scenarios=" + scenarios.Count);
        CleanupSmokeArtifacts(tmpId);
        yield return null;
        SetMode(3);
        yield return new WaitForSecondsRealtime(0.35f);
        rep.AppendLine("packMode=" + packMode + " packId=" + packId + " builtin=" + packBuiltin + " events=" + (scriptTree != null && scriptTree.Get("events") != null ? scriptTree.Get("events").Count : -1) + " packRootActive=" + (packRoot != null && packRoot.activeSelf) + " knobs=" + packRunKnobs.Count);
        yield return Snap(dir, "pk_01_initial.png");
        if (packTree == null || scriptTree == null)
        {
            rep.AppendLine("error=no pack loaded");
            File.WriteAllText(Path.Combine(dir, "pk_summary.txt"), rep.ToString(), Encoding.UTF8);
            Application.Quit();
            yield break;
        }
        rep.AppendLine("initial: pack=" + packId + " script=" + scriptFilePath + " title=" + packTree.S("title", ""));

        // 1) builtin read-only: run refused
        rep.AppendLine("act runBuiltin=" + ClickChipByName("P_run"));
        yield return new WaitForSecondsRealtime(0.3f);
        rep.AppendLine("readonly_proc=" + (sandboxProc != null) + " banner=" + (sandboxBannerText != null ? sandboxBannerText.text : ""));
        yield return Snap(dir, "pk_02_readonly.png");

        // 2) edits: title, group D count, group A belief, e02 text/stance/cred, add one event
        rep.AppendLine("act title=" + SetFieldTextOnly("P_title", "充电宝自燃传闻（冒烟版）"));
        yield return new WaitForSecondsRealtime(0.08f);
        rep.AppendLine("act g3count=" + SetFieldEndEdit("P_g3_count", "8"));
        yield return PkWait();
        var g3 = packTree.Get("groups") != null ? packTree.Get("groups").At(3) : null;
        rep.AppendLine("g3count_now=" + (g3 != null ? g3.I("count", -1) : -1));
        rep.AppendLine("act g0belief=" + SetFieldEndEdit("P_g0_belief", "0.30"));
        yield return PkWait();
        rep.AppendLine("g0belief_now=" + (packTree.Get("groups") != null && packTree.Get("groups").At(0) != null ? PkF(packTree.Get("groups").At(0).N("initial_belief", -1)) : "?"));
        packSelEvent = 1;
        QueuePackRebuild();
        yield return PkWait();
        rep.AppendLine("act ev_text=" + SetFieldTextOnly("P_ev_text", "快讯：网传某品牌充电宝充电时自燃，已有网友称被烫伤，厂商暂未回应。"));
        rep.AppendLine("act ev_stance=" + SetFieldEndEdit("P_ev_stance", "0.80"));
        yield return PkWait();
        rep.AppendLine("act ev_cred=" + SetFieldEndEdit("P_ev_cred", "0.55"));
        yield return PkWait();
        var e02 = scriptTree.Get("events") != null ? scriptTree.Get("events").At(1) : null;
        rep.AppendLine("e02=" + (e02 != null ? (e02.S("id", "?") + " stance " + PkF(e02.N("stance", -1)) + " cred " + PkF(e02.N("credibility", -1)) + " text " + e02.S("text", "")) : "?"));
        rep.AppendLine("act addEvent=" + ClickChipByName("P_addEvent"));
        yield return PkWait();
        var evsNow = scriptTree.Get("events");
        rep.AppendLine("sel=" + packSelEvent + " events=" + evsNow.Count + " newId=" + (packSelEvent >= 0 && packSelEvent < evsNow.Count ? evsNow.At(packSelEvent).S("id", "?") : "?"));
        rep.AppendLine("act ev_round=" + SetFieldEndEdit("P_ev_round", "5"));
        yield return PkWait();
        rep.AppendLine("act ev_sender=" + SetFieldTextOnly("P_ev_sender", "A-2"));
        rep.AppendLine("act ev_sdqc=" + ClickChipByName("P_sdqc_Support"));
        yield return PkWait();
        rep.AppendLine("act ev_text2=" + SetFieldTextOnly("P_ev_text", "用了两天暂时没事，但心里还是有点慌，先观察。"));
        rep.AppendLine("act ev_stance2=" + SetFieldEndEdit("P_ev_stance", "0.60"));
        yield return PkWait();
        var ne = packSelEvent >= 0 && packSelEvent < evsNow.Count ? evsNow.At(packSelEvent) : null;
        rep.AppendLine("newEv=" + (ne != null ? (ne.S("id", "?") + " R" + ne.I("round", -1) + " " + ne.S("sender", "?") + " " + ne.S("visibility", "?") + " " + ne.S("sdqc", "?") + " stance " + PkF(ne.N("stance", -1)) + " cond " + PRcptText(ne) + " text " + ne.S("text", "")) : "?"));
        rep.AppendLine("dirty=" + PackIsDirty() + " title=" + packTree.S("title", ""));
        yield return Snap(dir, "pk_03_edited.png");

        // 3) save as new pack id (体检 via --print-config inside the player)
        rep.AppendLine("act saveId=" + SetFieldTextOnly("P_saveId", tmpId));
        yield return new WaitForSecondsRealtime(0.08f);
        float ts = Time.realtimeSinceStartup;
        rep.AppendLine("act saveAs=" + ClickChipByName("P_saveAs"));
        yield return new WaitForSecondsRealtime(0.3f);
        yield return PkWait();
        rep.AppendLine("save_wall=" + (Time.realtimeSinceStartup - ts).ToString("0.0", CultureInfo.InvariantCulture) + " save_banner=" + (sandboxBannerText != null ? sandboxBannerText.text : ""));
        rep.AppendLine("after_save: packId=" + packId + " builtin=" + packBuiltin + " packFile=" + File.Exists(Path.Combine(sandboxRepo, "scenarios", "packs", tmpId + ".json")) + " scriptFile=" + File.Exists(Path.Combine(sandboxRepo, "scenarios", tmpId + ".json")) + " dirty=" + PackIsDirty() + " events=" + evsNow.Count + " saveNote=" + (packSaveNoteText != null ? packSaveNoteText.text : ""));
        yield return Snap(dir, "pk_04_saved.png");

        // 4) 试跑: seed 0, rounds 12, news_repeat 6, second_source_rounds 6
        rep.AppendLine("act seed=" + SetFieldTextOnly("P_runSeed", "0"));
        rep.AppendLine("act rounds=" + SetFieldTextOnly("P_runRounds", "12"));
        rep.AppendLine("act k_rep=" + SetFieldTextOnly("P_knob_news_repeat", "6"));
        rep.AppendLine("act k_ms=" + SetFieldTextOnly("P_knob_second_source_rounds", "6"));
        yield return new WaitForSecondsRealtime(0.1f);
        float t0 = Time.realtimeSinceStartup;
        rep.AppendLine("act run=" + ClickChipByName("P_run"));
        yield return new WaitForSecondsRealtime(0.3f);
        rep.AppendLine("run_started=" + (sandboxProc != null) + " banner=" + (sandboxBannerText != null ? sandboxBannerText.text : ""));
        bool mid = false;
        while (sandboxProc != null && Time.realtimeSinceStartup - t0 < 420f)
        {
            PollSandbox(true);
            if (!mid && sandboxProgress != null && sandboxProgress.stage == "run" && sandboxProgress.round >= 3)
            {
                mid = true;
                yield return Snap(dir, "pk_05_progress.png");
            }
            yield return null;
        }
        PollSandbox(true);
        float wall = Time.realtimeSinceStartup - t0;
        rep.AppendLine("run_state=" + sandboxState + " wall=" + wall.ToString("0.0", CultureInfo.InvariantCulture));
        if (sandboxProgress != null)
            rep.AppendLine("progress: stage=" + sandboxProgress.stage + " id=" + sandboxProgress.scenarioId + " round=" + sandboxProgress.round + "/" + sandboxProgress.rounds
                + " final=" + sandboxProgress.final.ToString("0.000000", CultureInfo.InvariantCulture) + " t50=" + sandboxProgress.t50 + " path=" + sandboxProgress.path);
        rep.AppendLine("done_banner=" + (sandboxBannerText != null ? sandboxBannerText.text : ""));
        rep.AppendLine("after_run: mode_pack=" + packMode + " cur=" + (LogScenarioId() ?? "-") + " scenarios=" + scenarios.Count + " packId=" + packId);
        yield return new WaitForSecondsRealtime(0.4f);
        yield return Snap(dir, "pk_06_done.png");
        SetMode(1);
        yield return new WaitForSecondsRealtime(0.45f);
        yield return Snap(dir, "pk_07_observer.png");
        rep.AppendLine("observer: obsMode=" + obsMode + " cur=" + (LogScenarioId() ?? "-") + " rounds=" + RoundsCount() + " obsAgent=" + obsAgent);
        SetMode(3);
        yield return new WaitForSecondsRealtime(0.35f);

        // 5) error path: knob out of range is refused before python starts
        rep.AppendLine("act k_bad=" + SetFieldTextOnly("P_knob_news_repeat", "99"));
        yield return new WaitForSecondsRealtime(0.08f);
        rep.AppendLine("act runBad=" + ClickChipByName("P_run"));
        yield return new WaitForSecondsRealtime(0.3f);
        rep.AppendLine("bad_proc=" + (sandboxProc != null) + " err_banner=" + (sandboxBannerText != null ? sandboxBannerText.text : ""));
        yield return Snap(dir, "pk_08_error.png");
        rep.AppendLine("act k_fix=" + SetFieldTextOnly("P_knob_news_repeat", "6"));
        yield return new WaitForSecondsRealtime(0.08f);

        // 6) save-as conflict: an existing pack id is refused (example_rumor untouched)
        rep.AppendLine("act saveId2=" + SetFieldTextOnly("P_saveId", "example_rumor"));
        yield return new WaitForSecondsRealtime(0.08f);
        rep.AppendLine("act saveAs2=" + ClickChipByName("P_saveAs"));
        yield return new WaitForSecondsRealtime(0.3f);
        rep.AppendLine("conflict_banner=" + (sandboxBannerText != null ? sandboxBannerText.text : "") + " packId=" + packId);
        yield return Snap(dir, "pk_09_conflict.png");

        foreach (var s in scenarios)
            rep.AppendLine("tab=" + s.log.meta.order + " " + s.log.meta.scenarioId + " short=" + s.log.meta.shortName + (s.fromSandbox ? " [sandbox]" : ""));

        // cleanup temp artifacts (pack + script + sandbox scenario + job progress)
        CleanupSmokeArtifacts(tmpId);
        try { string jf = Path.Combine(sandboxRepo, "runs", "sandbox", "jobs", "player_job.json"); if (File.Exists(jf)) File.Delete(jf); } catch (Exception) { }
        rep.AppendLine("cleanup: packGone=" + !File.Exists(Path.Combine(sandboxRepo, "scenarios", "packs", tmpId + ".json"))
            + " scriptGone=" + !File.Exists(Path.Combine(sandboxRepo, "scenarios", tmpId + ".json"))
            + " sandboxGone=" + !File.Exists(Path.Combine(sandboxRepo, "runs", "sandbox", "scenario_custom_" + tmpId + "_s0.json")));
        File.WriteAllText(Path.Combine(dir, "pk_summary.txt"), rep.ToString(), Encoding.UTF8);
        Application.Quit();
    }
}
