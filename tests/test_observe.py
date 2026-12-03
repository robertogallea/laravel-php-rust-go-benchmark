from pathlib import Path

import pytest

from bench.observe import calculated_code, decoded_fields, people_rows

FIX = Path(__file__).parent / "fixtures"
DECODED = {"Gender": "Male", "Birth date": "1985-04-12", "Birth place": "MILANO", "Omocodia variant": "No"}
PEOPLE = [("Giulia Bianchi", "BNCGLI90P63F839R"), ("Mario Rossi", "RSSMRA85D12F205O"), ("Luca Verdi", "VRDLCU78T01L219R")]


def fixture(name):
    return (FIX / name).read_text()


@pytest.mark.parametrize("app", ["rust", "php", "go"])
def test_decoded_fields_read_the_same_labelled_values_from_either_markup(app):
    assert decoded_fields(fixture(f"{app}_decode.html")) == DECODED


@pytest.mark.parametrize("app", ["rust", "php", "go"])
def test_people_rows_are_name_and_code_pairs_in_page_order(app):
    assert people_rows(fixture(f"{app}_people.html")) == PEOPLE


def test_calculated_code_comes_from_an_htmx_fragment():
    assert calculated_code(fixture("rust_calculate.html")) == "RSSMRA85D12F205O"


def test_calculated_code_comes_from_the_go_apps_htmx_fragment():
    assert calculated_code(fixture("go_calculate.html")) == "RSSMRA85D12F205O"


def test_calculated_code_comes_from_a_livewire_json_response():
    assert calculated_code(fixture("php_calculate.json")) == "RSSMRA85D12F205O"


def test_calculated_code_ignores_the_placeholder_example_and_reports_none_when_absent():
    assert calculated_code('<input placeholder="e.g. RSSMRA95E05F205Z">') is None
    assert calculated_code('{"components":[{"effects":{"html":"validation error"}}]}') is None
