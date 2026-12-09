import pytest

from timing import summarize


def test_summarize_unsorted_list():
    output_summary = summarize([3, 2, 1])

    assert output_summary.min_time == 1
    assert output_summary.max_time == 3
    assert output_summary.median_time == 2
    assert output_summary.sample_count == 3


def test_summarize_sample_with_same_values():
    output_summary = summarize([5, 5, 5, 5, 5, 5, 5])

    assert output_summary.min_time == 5
    assert output_summary.max_time == 5
    assert output_summary.median_time == 5
    assert output_summary.sample_count == 7


def test_summarize_even_number_of_samples():
    output_summary = summarize([3, 1, 4, 2])

    assert output_summary.min_time == 1
    assert output_summary.max_time == 4
    assert output_summary.median_time == 2.5
    assert output_summary.sample_count == 4


def test_summarize_single_sample():
    output_summary = summarize([1])

    assert output_summary.min_time == 1
    assert output_summary.max_time == 1
    assert output_summary.median_time == 1
    assert output_summary.sample_count == 1


def test_summarize_sample_with_outliers():
    output_summary = summarize([9, 1, 10, 2, 3])

    assert output_summary.min_time == 1
    assert output_summary.max_time == 10
    assert output_summary.median_time == 3
    assert output_summary.sample_count == 5


def test_summarize_empty_sample():
    with pytest.raises(ValueError, match="Input time list is empty"):
        summarize([])


def test_caller_list_is_unchanged_after_call():
    time_list = [3, 2, 1]

    summarize(time_list)

    assert time_list == [3, 2, 1]
