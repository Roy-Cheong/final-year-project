import pytest

from kpisampling.sampling import sample_size, simple_random_sample, stable_seed

# Reference table supplied by Ericsson (population, confidence %, margin, sample size)
ERICSSON_TABLE = [
    (10_000, 99, 0.03, 1_561),
    (10_000, 99, 0.01, 6_247),
    (1_000_000, 99, 0.03, 1_846),
    (1_000_000, 99, 0.01, 16_369),
    (10_000, 95, 0.03, 964),
    (10_000, 95, 0.01, 4_899),
    (1_000_000, 95, 0.03, 1_066),
    (1_000_000, 95, 0.01, 9_513),
]


@pytest.mark.parametrize("population,confidence,margin,expected", ERICSSON_TABLE)
def test_matches_reference_table(population, confidence, margin, expected):
    assert sample_size(population, confidence, margin) == expected


def test_never_larger_than_population():
    assert sample_size(60, 99, 0.01) <= 60


def test_small_population_needs_most_of_it():
    # 60 cells (size of the synthetic baseline network)
    assert sample_size(60, 95, 0.03) == 57


def test_invalid_margin():
    with pytest.raises(ValueError):
        sample_size(100, 95, 1.5)


def test_random_sample_unique_and_reproducible():
    ids = list(range(100))
    a = simple_random_sample(ids, 10, seed=1)
    b = simple_random_sample(ids, 10, seed=1)
    assert len(set(a)) == 10
    assert list(a) == list(b)


def test_stable_seed_never_changes():
    # fixed values: hash() would give a different number in every new Python process
    assert stable_seed("cell", "region", "urban") == 3258306935
    assert stable_seed("cell", "region", "urban") != stable_seed("cell", "region", "rural")


def test_wilson_interval():
    import pytest
    from kpisampling.evaluate import wilson_interval

    lo, hi = wilson_interval(1960, 2000)
    assert lo < 98.0 < hi
    assert lo == pytest.approx(97.3, abs=0.1) and hi == pytest.approx(98.5, abs=0.1)
    assert wilson_interval(2000, 2000)[1] == pytest.approx(100.0)   # never above 100%
    assert wilson_interval(0, 10)[0] == pytest.approx(0.0, abs=1e-9)
