from .context import for_mode


def main():
    question = "青禾项目从申请到获批经过几天？"
    memories = [
        dict(id="a", recorded_at="2026-03-10", content="昨天提交了青禾项目的申请。"),
        dict(id="b", recorded_at="2026-03-12", content="远山项目今天获批。"),
        dict(id="c", recorded_at="2026-03-15", content="青禾项目昨天获批。"),
    ]
    for mode in "BCDEF":
        result = for_mode(mode, question, memories)
        print(f"\n[{mode}] +{len(result.text)} 字符")
        print(result.text or "原提示词不变")


if __name__ == "__main__":
    main()
