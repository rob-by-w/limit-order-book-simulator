import itertools
import platform
import random
import time
from os import cpu_count

import pytest

from timing import EnvInfo, summarize, timer, time_overhead, repeat_with_warm_up, percentiles, format_time_ns, \
    collect_env_info, format_env_info

INVALID_WARM_UP_RUN_NUM_ERROR_MSG = "Number of warm up runs must be 0 or greater, got"
INVALID_TIMED_REP_RUN_NUM_ERROR_MSG = "Number of timed reps must be greater than 0, got"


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


@pytest.mark.parametrize("input_function, expected_output", [
    (lambda: 1 + 1, 2),
    (lambda: "abc" + "def", "abcdef"),
    (lambda: time.sleep(0.01), None),
])
def test_time_pass_through_callable(input_function, expected_output):
    output = timer(input_function)

    assert output.function_output == expected_output


def test_timer_run_callable_once():
    output_list = []
    count_function = itertools.count()

    for _ in range(5):
        output = timer(lambda: next(count_function))
        output_list.append(output.function_output)

    assert output_list == [0, 1, 2, 3, 4]


def test_elapsed_time_is_greater_than_callable_required_time():
    output = timer(lambda: time.sleep(0.01))

    assert output.elapsed_ns >= 10 * 1_000_000  # 10 ms in ns


def test_elapsed_time_is_integer():
    output = timer(lambda: time.sleep(0.01))

    assert isinstance(output.elapsed_ns, int)


@pytest.mark.parametrize("sample_number", [
    1, 5, 10
])
def test_time_overhead_sample_count(sample_number):
    output = time_overhead(sample_number)

    assert output.sample_count == sample_number
    assert output.min_time <= output.median_time <= output.max_time
    assert output.min_time >= 0


@pytest.mark.parametrize("sample_number", [
    -5, -1, 0
])
def test_time_overhead_with_invalid_sample_count(sample_number):
    with pytest.raises(ValueError, match="Sample number must be greater than 0, got"):
        time_overhead(sample_number)


class Recorder:
    def __init__(self):
        self.created = []
        self.received = []
        self.call_count = itertools.count()

    def factory(self):
        new_object = object()
        self.created.append(new_object)

        return new_object

    def run(self, object_test):
        self.received.append(object_test)

        return next(self.call_count)


@pytest.fixture
def recorder():
    return Recorder()


def test_factory_and_run_functions_are_called_during_warm_up_and_repetition(recorder):
    repeat_with_warm_up(recorder.factory, recorder.run, 2, 3)

    assert len(recorder.created) == 5
    assert len(recorder.received) == 5


def test_run_function_receives_new_state(recorder):
    repeat_with_warm_up(recorder.factory, recorder.run, 2, 3)

    assert all(recorder.created[idx] is recorder.received[idx] for idx in range(len(recorder.created)))
    assert len(set(id(obj) for obj in recorder.created)) == len(recorder.created)


def test_run_output_count_match_no_of_repetition(recorder):
    output_list = repeat_with_warm_up(recorder.factory, recorder.run, 2, 3)

    assert len(output_list) == 3
    assert [output.function_output for output in output_list] == [2, 3, 4]


def test_run_repeat_without_warm_up(recorder):
    output_list = repeat_with_warm_up(recorder.factory, recorder.run, 0, 3)

    assert len(output_list) == 3
    assert [output.function_output for output in output_list] == [0, 1, 2]


def test_run_output_elapsed_time_is_integer(recorder):
    output_list = repeat_with_warm_up(recorder.factory, recorder.run, 2, 3)

    assert all(isinstance(output.elapsed_ns, int) for output in output_list)


@pytest.mark.parametrize("warm_up_count, repetition_count, error_message", [
    (-1, 5, INVALID_WARM_UP_RUN_NUM_ERROR_MSG),
    (0, -2, INVALID_TIMED_REP_RUN_NUM_ERROR_MSG),
    (2, -1, INVALID_TIMED_REP_RUN_NUM_ERROR_MSG),
    (2, 0, INVALID_TIMED_REP_RUN_NUM_ERROR_MSG),
    (0, 0, INVALID_TIMED_REP_RUN_NUM_ERROR_MSG),
    (-1, -4, INVALID_WARM_UP_RUN_NUM_ERROR_MSG)
])
def test_repeat_with_warm_up_with_invalid_counts(recorder, warm_up_count, repetition_count, error_message):
    with pytest.raises(ValueError, match=error_message):
        repeat_with_warm_up(recorder.factory, recorder.run, warm_up_count, repetition_count)

    assert recorder.created == []


@pytest.mark.parametrize("sample_list, expected_p50, expected_p99, expected_p99_9", [
    (list(range(101)), 50, 99, 99.9),
    (list(range(1, 6)), 3, 4.96, 4.996)

])
def test_percentile_output_is_correct(sample_list, expected_p50, expected_p99, expected_p99_9):
    random.Random(0).shuffle(sample_list)

    percentile_output = percentiles(sample_list)

    assert percentile_output.p50 == pytest.approx(expected_p50)
    assert percentile_output.p99 == pytest.approx(expected_p99)
    assert percentile_output.p99_9 == pytest.approx(expected_p99_9)


def test_percentile_sample_count_equals_input_length():
    sample_list = list(range(100))
    random.Random(0).shuffle(sample_list)

    percentile_output = percentiles(sample_list)

    assert percentile_output.sample_count == len(sample_list)


@pytest.mark.parametrize("sample_list", [
    [1], []
])
def test_percentile_less_than_two_samples(sample_list):
    with pytest.raises(ValueError, match="Input samples are less than 2, got"):
        percentiles(sample_list)


def test_percentile_does_not_change_original_sample_list():
    sample_list = list(range(100))
    random.Random(0).shuffle(sample_list)

    original_sample_list = list(sample_list)

    percentiles(sample_list)

    assert original_sample_list == sample_list


@pytest.mark.parametrize("time_ns, expected_output", [
    (42, "42 ns"),
    (1_234, "1.23 us"),
    (500_000, "500.00 us"),
    (1_234_567, "1.23 ms"),
    (33_000_000, "33.00 ms"),
    (1_234_567_890, "1.23 s"),
    (33_000_001_890, "33.00 s"),
    (2_000_000_000_000, "2000.00 s")
])
def test_format_time_ns_return_correct_unit(time_ns, expected_output):
    output = format_time_ns(time_ns)

    assert output == expected_output


@pytest.mark.parametrize("time_ns, expected_output", [
    (994, "994 ns"),
    (995, "995 ns"),
    (999, "999 ns"),
    (1_000, "1.00 us"),
    (996_000, "996.00 us"),
    (999_000, "999.00 us"),
    (999_107, "999.11 us"),
    (999_994, "999.99 us"),
    (999_996, "1.00 ms"),
    (1_000_000, "1.00 ms"),
    (999_994_005, "999.99 ms"),
    (999_999_999, "1.00 s"),
    (1_000_000_000, "1.00 s"),
    (-996_000, "-996.00 us"),
    (-999_107, "-999.11 us"),
    (-999_994, "-999.99 us"),
    (-999_996, "-1.00 ms"),
    (-999_999_999, "-1.00 s"),
    (999_000_000_005, "999.00 s"),
    (999_996_000_000, "1000.00 s")
])
def test_format_time_ns_boundaries(time_ns, expected_output):
    output = format_time_ns(time_ns)

    assert output == expected_output


def test_format_time_ns_return_na_for_none():
    output = format_time_ns(None)
    assert output == "n/a"


@pytest.mark.parametrize("time_ns, expected_output", [
    (-42, "-42 ns"),
    (-1_234, "-1.23 us"),
    (-500_000, "-500.00 us"),
    (-1_234_567, "-1.23 ms"),
    (-33_000_000, "-33.00 ms"),
    (-1_234_567_890, "-1.23 s"),
    (-33_000_001_890, "-33.00 s"),
])
def test_format_time_ns_with_negative_input(time_ns, expected_output):
    output = format_time_ns(time_ns)

    assert output == expected_output


@pytest.mark.parametrize("time_ns, expected_output", [
    (29.8, "30 ns"),
    (228.6583, "229 ns"),
    (1.2340, "1 ns"),
    (999.4, "999 ns"),
    (999.6, "1.00 us"),
    (-29.8, "-30 ns"),
    (-228.6583, "-229 ns"),
    (-1.2340, "-1 ns"),
    (-999.6, "-1.00 us"),
])
def test_format_time_ns_with_float_ns(time_ns, expected_output):
    output = format_time_ns(time_ns)

    assert output == expected_output


@pytest.mark.parametrize("time_ns", [
    0, -0.0, 0.4, -0.4
])
def test_format_time_ns_with_zero_ns(time_ns):
    output = format_time_ns(time_ns)

    assert output == "0 ns"


@pytest.mark.parametrize("time_ns, expected_output", [
    (2.5, "2 ns"),
    (3.5, "4 ns"),
])
def test_format_time_ns_with_point_five_decimal_round_to_even_number(time_ns, expected_output):
    output = format_time_ns(time_ns)

    assert output == expected_output


@pytest.mark.parametrize("time_ns", [
    float("nan"),
    float("-nan"),
    float("inf"),
    float("-inf"),
])
def test_format_time_ns_with_nan_input(time_ns):
    with pytest.raises(ValueError, match="Input time must be a finite number, got "):
        format_time_ns(time_ns)


def generate_env_info(cpu_count, clock_resolution_ns):
    return EnvInfo(
        python_version="3.14.8",
        python_implementation="CPython",
        os_name="Darwin",
        os_release="24.1.0",
        machine_architecture="arm64",
        cpu_count=cpu_count,
        clock_resolution_ns=clock_resolution_ns
    )


@pytest.mark.parametrize("env_info, expected_output", [
    (generate_env_info(10, 42),
     "Python 3.14.8 (CPython) | Darwin 24.1.0 arm64 | 10 CPUs | perf_counter resolution 42 ns"),
    (generate_env_info(0, 42),
     "Python 3.14.8 (CPython) | Darwin 24.1.0 arm64 | 0 CPUs | perf_counter resolution 42 ns"),
])
def test_format_env_info_return_correct_format(env_info, expected_output):
    assert format_env_info(env_info) == expected_output


def test_format_env_info_with_unknown_cpu_count():
    env_info = generate_env_info(None, 42)

    assert format_env_info(env_info).split(" | ")[2] == "unknown CPUs"


def test_format_env_info_return_one_line():
    env_info = generate_env_info(10, 42)

    assert format_env_info(env_info).count("\n") == 0


@pytest.mark.parametrize("env_info, expected_output", [
    (generate_env_info(10, 42), "perf_counter resolution 42 ns"),
    (generate_env_info(10, 41.87), "perf_counter resolution 42 ns"),
    (generate_env_info(10, 1000), "perf_counter resolution 1.00 us")
])
def test_format_env_info_return_formatted_clock_resolution_ns(env_info, expected_output):
    clock_info = format_env_info(env_info).split(" | ")[-1]

    assert clock_info == expected_output


def test_collect_env_info_return_envinfo_class():
    env_info = collect_env_info()

    assert isinstance(env_info, EnvInfo)


def test_collect_env_info_return_correct_value():
    env_info = collect_env_info()

    assert env_info.python_version == platform.python_version()
    assert 1 <= env_info.clock_resolution_ns <= 1_000_000


def test_clock_segment_must_not_read_zero_ns():
    clock_info = format_env_info(collect_env_info()).split(" | ")[-1]

    assert clock_info != "perf_counter resolution 0 ns"
