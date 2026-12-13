from sai_research_office.token_budget import NEW_RUN_TOKEN_LIMIT, workload_plan


def test_new_runs_are_capped_at_seven_million():
    assert NEW_RUN_TOKEN_LIMIT == 7_000_000


# 80만을 넘는 실행은 조사(D)까지 비율로 나눠 받는다.
def test_seven_million_run_gives_research_its_share():
    plan = workload_plan(7_000_000)
    amounts = {a: v.tokens for a, v in plan.allocations.items()}
    assert sum(amounts.values()) + plan.contingency_tokens == 7_000_000
    assert amounts['D'] == 2_100_000 and amounts['E'] == 2_800_000
    assert amounts['E'] >= plan.final_verification_tokens == 160_000


def test_runs_up_to_800k_keep_their_split():
    plan = workload_plan(800000)
    assert {a: v.tokens for a, v in plan.allocations.items()} == {'B': 70000, 'C': 60000, 'D': 90000, 'E': 470000, 'F': 80000}


# 서진시스템 실행 f2b220a0: 100만 실행에서 보호분 20만이 E 26만에 묶여 수집 검사 중 예산이 끊겼다.
def test_large_runs_protect_final_verification_at_160k_and_leave_e_room_for_guards():
    for total in (1_000_000, 2_000_000, 7_000_000):
        plan = workload_plan(total)
        assert plan.final_verification_tokens == 160_000
        assert plan.allocations['E'].tokens - plan.final_verification_tokens >= 100_000
    assert workload_plan(800000).final_verification_tokens == 160_000
    assert workload_plan(500000).final_verification_tokens == 100_000


def test_a_large_plan_still_needs_the_160k_protection():
    import pytest
    from sai_research_office.models import TokenBudgetPlan
    raw = workload_plan(1_000_000).model_dump()
    with pytest.raises(ValueError):
        TokenBudgetPlan.model_validate({**raw, 'final_verification_tokens': 159_999, 'final_review_tokens': 0})


def test_each_company_share_keeps_the_160k_protection():
    plan = workload_plan(2_000_000, units=2)  # 두 기업 × 100만
    assert plan.final_verification_tokens == 320_000
    assert plan.allocations['E'].tokens - plan.final_verification_tokens == 2 * 240_000
    two_default = workload_plan(1_600_000, units=2)  # 두 기업 × 80만은 기존 20% 그대로
    assert two_default.final_verification_tokens == 320_000 and two_default.allocations['E'].tokens == 940_000
