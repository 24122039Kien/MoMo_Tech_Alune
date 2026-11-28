"""Scam Guard rules: every example of rules.yaml, folding, quotes, combinations."""

import pytest
import yaml

from alune.scam.rules import RULES_FILE, as_scam_signals, check, fold

SPEC = yaml.safe_load(RULES_FILE.read_text(encoding="utf-8"))
MATCHES = [(s["code"], e) for s in SPEC["signals"] for e in s["match_examples"]]
SAFES = [(s["code"], e) for s in SPEC["signals"] for e in s["safe_examples"]]


@pytest.mark.parametrize(("code", "text"), MATCHES)
def test_rule_fires_on_its_examples(code, text):
    assert code in check(text).codes


@pytest.mark.parametrize(("code", "text"), SAFES)
def test_rule_stays_quiet_on_its_safe_examples(code, text):
    assert code not in check(text).codes


def test_fold_removes_tricks_and_keeps_positions():
    text = "Chuyển p.h.í hồ sơ, c0 g4i x1nh 2tr"
    folded, mapping = fold(text)
    assert folded == "chuyen phi ho so, co gai xinh 2tr"
    assert len(mapping) == len(folded)
    assert text[mapping[folded.index("phi")]] == "p"


def test_quotes_are_verbatim_even_through_tricks():
    text = "Bạn cần chuyển P.H.Í HỒ SƠ 500k để được giải ngân"
    result = check(text)
    assert result.risk == "high" and "ADVANCE_FEE" in result.codes
    for s in as_scam_signals(result):
        assert s["quote"] and s["quote"] in text


def test_real_otp_message_is_not_an_otp_request():
    assert check("Ma OTP cua ban la 123456, khong chia se cho bat ky ai").risk == "low"


def test_bank_phishing_is_caught_by_the_combination():
    text = (
        "Vietcombank: tai khoan cua quy khach se bi tam khoa do chua cap nhat "
        "sinh trac hoc. Truy cap vcb-xacthuc.com de cap nhat"
    )
    result = check(text)
    assert {"PHISHING_BANK", "LOOKALIKE_DOMAIN"} <= result.codes
    assert result.risk == "high" and result.scam_type == "phishing_link"


def test_official_domain_is_not_a_lookalike():
    for text in [
        "Tai app tai momo.vn hoac vietcombank.com.vn",
        "Uu dai tai viettelmoney.vn/data va viettelmoney.go.link/abc",
    ]:
        assert "LOOKALIKE_DOMAIN" not in check(text).codes, text
    assert "LOOKALIKE_DOMAIN" in check("Nhan qua tai momo-live.vip ngay").codes


def test_weak_words_of_one_group_are_capped():
    # many pressure words, nothing else: never more than the pressure group's cap
    result = check("gap gap khan cap het han qua han ngay lap tuc")
    assert result.risk != "high"


def test_ordinary_chats_are_low():
    for text in [
        "Mẹ chuyển tiền ăn tháng này rồi nhé con",
        "Chia tiền lẩu tối qua mỗi đứa 120k nha",
        "Mai 7h học bù ở phòng A2",
        "Hóa đơn điện tháng 11 của bạn là 245.000đ",
    ]:
        assert check(text).risk == "low", text
