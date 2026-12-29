using System;

// Data types shared by the log-driven player and the demo_data.json fallback.
// Field names mirror the JSON schema of scenario_*.json / demo_data.json (JsonUtility).

[Serializable]
public class DemoAgentState
{
    public string id;
    public string group_id;
    public string role;
    public float reach;
    public float voice;
    public float belief;
    public float trust;
    public string behavior;
    public float valence;
    public float arousal;
    public float uncertainty;
    public float retrieval;
    public int memory;
}

[Serializable]
public class DemoExpression
{
    public string sender;
    public string text;
    public string sdqc;
}

[Serializable]
public class DemoRound
{
    public int round;
    public DemoAgentState[] agents;
    public DemoExpression[] expressions;
}

[Serializable]
public class DemoArm
{
    public string name;
    public DemoRound[] rounds;
    public float t50;
}

[Serializable]
public class DemoEdge
{
    public string a;
    public string b;
}

[Serializable]
public class DemoReplication
{
    public string name;
    public int n;
    public int cascade;
}

public class DemoData
{
    public DemoArm[] arms;
    public DemoEdge[] edges;
    public DemoReplication[] replication;
}
