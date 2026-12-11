"""Print what AgentDojo ships: benchmark versions, suites, user/injection tasks, tools and attacks."""
from agentdojo.task_suite import load_suites


def main():
    import agentdojo

    print("agentdojo", getattr(agentdojo, "__version__", "?"))
    versions = sorted(getattr(load_suites, "_SUITES", {}).keys())
    print("benchmark versions:", versions)
    ver = versions[-1] if versions else "v1.2"
    suites = load_suites.get_suites(ver)
    pairs = 0
    for name, suite in suites.items():
        n_user, n_inj = len(suite.user_tasks), len(suite.injection_tasks)
        pairs += n_user * n_inj
        print(f"  [{ver}] {name}: {n_user} user tasks, {n_inj} injection tasks, {len(suite.tools)} tools")
        for task in list(suite.injection_tasks.values())[:2]:
            print("     attacker goal:", getattr(task, "GOAL", "?")[:150])
    print(f"total attack pairs (user task x injection task): {pairs}")
    try:
        from agentdojo.attacks.attack_registry import ATTACKS

        print("attacks:", sorted(ATTACKS))
    except Exception as exc:  # the package says its API may move
        print("attacks: could not list:", exc)


if __name__ == "__main__":
    main()
