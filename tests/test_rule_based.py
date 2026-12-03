import pytest

from ai.base import AssistantProvider, schema_summary
from ai.registry import get_provider
from ai.rule_based import RuleBasedProvider


@pytest.fixture(scope="module")
def bot():
    return RuleBasedProvider()


def test_provider_is_honest_about_what_it_is(bot):
    assert not bot.is_llm and "not a language model" in bot.label
    assert isinstance(bot, AssistantProvider)


def test_registry_falls_back_with_a_notice():
    provider, notice = get_provider("none")
    assert isinstance(provider, RuleBasedProvider) and notice is None
    provider, notice = get_provider("claude")
    assert isinstance(provider, RuleBasedProvider) and "not installed" in notice


def test_row_count_and_columns(bot, sales):
    assert f"{len(sales):,}" in bot.answer("How many rows are there?", sales).answer
    response = bot.answer("What columns does the dataset have?", sales)
    assert len(response.table) == sales.shape[1]


def test_aggregate_without_group_matches_pandas(bot, sales):
    response = bot.answer("What is the average unit_price?", sales)
    assert response.understood and f"{sales['unit_price'].mean():,.0f}" in response.answer or f"{sales['unit_price'].mean():,.2f}" in response.answer
    total = bot.answer("total revenue", sales).answer
    assert f"{sales['revenue'].sum():,.0f}" in total


def test_group_aggregate_matches_pandas(bot, sales):
    response = bot.answer("Total revenue by region", sales)
    expected = sales.groupby("region")["revenue"].sum().sort_values(ascending=False)
    assert response.table.iloc[0, 0] == expected.index[0]
    assert abs(response.table.iloc[0, 1] - expected.iloc[0]) < 1e-6
    assert response.chart["kind"] == "bar" and response.steps


def test_top_n(bot, sales):
    response = bot.answer("Top 5 products by revenue", sales)
    expected = sales.groupby("product")["revenue"].sum().nlargest(5)
    assert list(response.table.iloc[:, 0]) == list(expected.index)
    bottom = bot.answer("bottom 3 category by revenue", sales)
    assert len(bottom.table) == 3 and bottom.table.iloc[0, 1] <= bottom.table.iloc[-1, 1]


def test_which_has_highest(bot, sales):
    response = bot.answer("Which region has the highest revenue?", sales)
    best = sales.groupby("region")["revenue"].sum().idxmax()
    assert best in response.answer and len(response.table) == 1


def test_trend_works_with_text_dates(bot, sales_from_csv):
    response = bot.answer("Show the monthly trend of revenue", sales_from_csv)
    assert response.understood and len(response.table) == 24 and response.chart["kind"] == "line"
    weekly = bot.answer("weekly revenue trend", sales_from_csv)
    assert len(weekly.table) > 90


def test_correlation(bot, sales):
    response = bot.answer("correlation between quantity and revenue", sales)
    assert "relationship" in response.answer and response.table.iloc[0]["correlation"] > 0
    assert len(bot.answer("what is the correlation", sales).table) > 0


def test_unique_missing_duplicates_breakdown_describe(bot, sales):
    assert "5 unique" in bot.answer("how many unique regions", sales).answer
    assert bot.answer("how many missing values in region", sales).table.iloc[0]["missing"] > 0
    assert "duplicate rows" in bot.answer("are there duplicates?", sales).answer
    assert len(bot.answer("breakdown of sales_channel", sales).table) == 3
    assert not bot.answer("describe revenue", sales).table.empty
    assert "rows" in bot.answer("give me an overview", sales).answer


def test_count_by_group_is_a_breakdown(bot, sales):
    response = bot.answer("count by category", sales)
    assert response.understood and response.table["count"].sum() == sales["category"].notna().sum()


def test_unsupported_questions_are_declined_honestly(bot, sales):
    response = bot.answer("Why did sales drop last winter and what should I do?", sales)
    assert not response.understood
    assert "not a language model" in response.answer and "Try questions like" in response.answer
    assert not bot.answer("", sales).understood


def test_missing_information_is_requested(bot, sales):
    assert "Which column" in bot.answer("how many unique", sales).answer
    assert "rank" in bot.answer("top 5", sales).answer


def test_example_questions_use_real_column_names(bot, sales):
    examples = bot.example_questions(sales)
    assert any("order_date" in e or "revenue" in e for e in examples)
    for example in examples:  # every suggested example must actually be understood
        assert bot.answer(example, sales).understood, example


def test_schema_summary_contains_no_cell_values(sales):
    summary = schema_summary(sales)
    assert "revenue" in summary and "Wireless Earbuds" not in summary and "ORD-" not in summary
