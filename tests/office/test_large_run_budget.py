from sai_research_office.token_budget import NEW_RUN_TOKEN_LIMIT, workload_plan


def test_new_runs_are_capped_at_seven_million():
    assert NEW_RUN_TOKEN_LIMIT == 7_000_000


# 80만을 넘는 실행은 조사(D)까지 비율로 나눠 받는다.
def test_seven_million_run_gives_research_its_share():
    plan = workload_plan(7_000_000)
    amounts = {a: v.tokens for a, v in plan.allocations.items()}
    assert sum(amounts.values()) + plan.contingency_tokens == 7_000_000
    assert amounts['D'] == 3_080_000
    assert amounts['E'] >= plan.final_verification_tokens == 1_400_000


def test_runs_up_to_800k_keep_their_split():
    plan = workload_plan(800000)
    assert {a: v.tokens for a, v in plan.allocations.items()} == {'B': 70000, 'C': 60000, 'D': 90000, 'E': 470000, 'F': 80000}
