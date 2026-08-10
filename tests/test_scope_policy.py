import pytest

from med_evidence_agent.scope_policy import is_obviously_out_of_scope


@pytest.mark.parametrize(
    "topic",
    [
        "今天星期几",
        "现在几点？",
        "hello",
        "讲个笑话",
        "12 * 8 =",
        "上海明天天气怎么样",
        "帮我看看某公司的股票价格",
        "用 Python代码 写个排序算法",
    ],
)
def test_obvious_non_medical_topics_are_out_of_scope(topic: str) -> None:
    assert is_obviously_out_of_scope(topic) is True


@pytest.mark.parametrize(
    "topic",
    [
        "今天发布的高血压临床研究",
        "运动与睡眠质量的系统综述",
        "天气变化与关节疼痛的医学证据",
        "咖啡摄入与全因死亡率的队列研究",
        "systematic review of exercise for hypertension",
        "咖啡摄入影响",
    ],
)
def test_medical_or_ambiguous_topics_continue_to_agent(topic: str) -> None:
    assert is_obviously_out_of_scope(topic) is False
