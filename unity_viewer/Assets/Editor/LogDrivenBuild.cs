using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

public static class LogDrivenBuild
{
    private const string ScenePath = "Assets/Scenes/LogDrivenDemo.unity";
    private const string ExePath = "Build/SmartwatchLogDriven.exe";

    [MenuItem("Tools/Smartwatch Demo/Create Log-Driven Scene")]
    public static void BuildScene()
    {
        Directory.CreateDirectory("Assets/Scenes");
        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        var go = new GameObject("LogDrivenDemo");
        go.AddComponent<LogDrivenDemo>();
        EditorSceneManager.SaveScene(scene, ScenePath);
        AssetDatabase.SaveAssets();
        AssetDatabase.Refresh();
        Debug.Log("Built log-driven scene: " + ScenePath);
    }

    [MenuItem("Tools/Smartwatch Demo/Build Log-Driven Player")]
    public static void BuildPlayer()
    {
        BuildScene();
        Directory.CreateDirectory("Build");
        var options = new BuildPlayerOptions
        {
            scenes = new[] { ScenePath },
            locationPathName = ExePath,
            target = BuildTarget.StandaloneWindows64,
            options = BuildOptions.None
        };
        var report = BuildPipeline.BuildPlayer(options);
        Debug.Log("Log-driven build result: " + report.summary.result + " / " + report.summary.totalSize);
        if (report.summary.result != UnityEditor.Build.Reporting.BuildResult.Succeeded)
            throw new System.Exception("Log-driven build failed: " + report.summary.result);
    }
}
