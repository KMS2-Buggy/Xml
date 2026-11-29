"""Restore Korean UI strings after Weblate regeneration."""
from pathlib import Path
import re
import xml.etree.ElementTree as ET

TRANSLATIONS = {
    "korflash": {
        "$s_quest_guide_tooltip_party_search": r"<FONT color='#FFD200' size='15' >파티 찾기</FONT>\n\n던전에 함께 입장할 파티원을 모집하면 바로 이동할 수 있습니다.\n이미 파티에 속해 있어도\n<FONT color='#45D1FF'>[파티 찾기]</FONT>를 눌러 추가로 모집할 수 있습니다.\n\n현재 파티로 바로 입장하려면 던전 정보에서\n<FONT color='#45D1FF'>[현재 파티로 입장]</FONT>을 누르세요.",
        "$s_gamemenu_popup_survival": "머쉬킹 챔피언십",
        "$s_gamemenu_popup_mushking_royal": "머쉬킹 로얄",
        "$s_meratmarket_text_register_notice_warning_music_score": r"<FONT size='12' >악보는 20회 연주할 수 있는 상태로 판매됩니다.\n악보 등록 및 판매 수수료는 면제되며, 판매 금액은 해당 월 누적 판매 금액에 포함되지 않습니다.",
        "$s_dailymission_point": "주간 미션 포인트",
        "$s_dailymission_title": "모험 수첩",
        "$s_dailymission_start": "미션 시작!",
        "$s_dailymission_mp": "포인트",
        "$s_dailymission_mp_start": "0포인트",
        "$s_dailymission_mp_info": r"<FONT color='#FFD200' size='15' >주간 미션 포인트</FONT>\n<FONT size='3'> </FONT>\n매일 새로 받은 일일 미션을 완료하면 주간 미션 포인트를 얻습니다.\n주간 미션 포인트를 모으면 주간 보상을 받을 수 있습니다.\n<FONT size='3'> </FONT>\n일일 미션은 매일 자정에 갱신됩니다.\n주간 미션 포인트와 보상은 매주 금요일 자정에 초기화됩니다.",
    },
    "stringcommon": {
        "s_word_item_title_create": "무기의 봉인이 풀려 숨겨진 능력을 발견했습니다.",
        "s_cannot_charge_merat": "메럿이 부족합니다.",
        "s_party_err_vote_cannot_kick_vote_only_dungeon": "던전에서 전투 중에만 사용할 수 있습니다.",
        "s_beauty_msg_error_color": "이 색상은 사용할 수 없습니다.",
        "s_word_item_title_none": "무뎌진 {0}",
        "s_word_item_title_kill": "{0}명을 쓰러뜨린 {1}",
        "s_word_item_title_master": "봉인이 풀린 {0}",
        "s_word_item_title_status": "{0} {1}% 증가",
        "s_word_item_title_hidden": "봉인된 능력",
        "s_action_pickup": "아이템 줍기",
        "s_tooltip_gamemenu_mushking_royal": r"<FONT color='#FFD200' size='15' >머쉬킹 챔피언십</FONT>\n<FONT size='3'></FONT>\n머쉬킹 챔피언십 정보를 확인하고 참가를 신청할 수 있습니다.",
        "s_common_gacha_item_name": "{0} ({1}회)",
        "s_room_dungeon_error_used_reset_united_reward": r"이번 주에는 이미 보상 횟수를 초기화했습니다.\n금요일 밤 12시 이후 다시 시도해 주세요.",
        "s_room_dungeon_error_still_have_united_reawrd": r"주간 보상 횟수가 남아 있습니다.\n모두 사용한 뒤 다시 시도해 주세요.",
        "s_room_dungeon_error_shutdown_united_reawrd_reset": "(베타) 주간 보상 횟수 초기화 기능은 외부 테스트 중으로 현재 이용할 수 없습니다.",
        "s_dungeonRoom_use_extra_coupon": "<FONT color='#FFD200'>[{0}]</FONT> 사용",
        "s_dungeonSearch_confirm_united_reward_reset": r"주간 보상 횟수를 모두 사용하면 주 1회 초기화할 수 있습니다(계정당 캐릭터 1명).\n\n<FONT color='#00A2ED'>한 번 초기화하면 다음 금요일 밤 12시 이후에 다시 초기화할 수 있습니다.</FONT>\n\n현재 캐릭터의 주간 보상 횟수를 초기화하시겠습니까?",
        "s_dungeonSearch_success_united_reward_reset": "주간 보상 횟수를 초기화했습니다.",
        "s_itemremake_scroll_notice_item_condition": "옵션 변경권 설명에 명시된 아이템에만 사용할 수 있습니다.",
        "s_itemremake_scroll_notice_item_condition_pet": "추가 옵션 변경권 설명에 명시된 펫에만 사용할 수 있습니다.",
        "s_itemsocketsystem_socket_maxcount": "소켓 +{0}개",
        "s_pesca_promotion_reward": "[페스카의 선물] 추가 보상을 획득했습니다: {0}.",
        "s_stefan_promotion_reward": "[스테판의 선물] 추가 보상을 획득했습니다: {0}.",
        "s_item_repacking_limit_count": "<FONT color='#FFD200'>재포장 {0}회 가능(재포장 시 트레이더스 리본 필요)</FONT>",
        "s_meratmarket_buy_fail_music_score_by_merat_grade": "레드 메럿으로는 악보를 구매할 수 없습니다.",
        "s_meratmarket_error_add_basket_by_music_score": "악보는 바로 구매만 가능합니다.",
    },
}

def apply_all(root, check):
    for name, translations in TRANSLATIONS.items():
        path = Path(root) / "Xml" / "string" / "kr" / f"{name}.xml"
        tree = ET.parse(path, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
        changed = 0
        for key, value in translations.items():
            rows = [row for row in tree.getroot().findall("key")
                    if row.get("id") == key and row.get("locale", "") in ("", "KR")
                    and (key != "s_itemsocketsystem_socket_maxcount" or not row.get("feature"))
                    and (key != "s_item_repacking_limit_count" or row.get("feature") == "ItemRePackingHide")]
            if len(rows) != 1:
                raise ValueError(f"{path}: expected one Korean entry for {key}, found {len(rows)}")
            row = rows[0]
            old = row.get("value", "")
            if old == value:
                continue
            if check:
                raise ValueError(f"{path}: unapplied Korean translation: {key}")
            for pattern in (r"\{\d+\}", r"</?FONT\b[^>]*>", r"\\\n"):
                if sorted(re.findall(pattern, old)) != sorted(re.findall(pattern, value)):
                    raise ValueError(f"{path}: format mismatch for {key}")
            row.set("value", value)
            changed += 1
        if changed:
            temporary = path.with_suffix(".xml.tmp")
            tree.write(temporary, encoding="utf-8", xml_declaration=True)
            temporary.replace(path)
        print(f"{path.name}: {len(translations)} Korean translations verified ({changed} updated)")

    # NPC titles without a feature can override the localized feature-specific title.
    for filename, npc_id, original, translated in (
        ("npcfunctionname", "11000255", "理发店店长", "헤어샵 원장"),
        ("npctitle", "11000254", "发型咨询师", "헤어스타일 상담사"),
    ):
        path = Path(root) / "Xml" / "string" / "kr" / f"{filename}.xml"
        tree = ET.parse(path, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
        rows = [row for row in tree.getroot().findall("key")
                if row.get("id") == npc_id and not row.get("feature")
                and row.get("locale", "") in ("", "KR")]
        if len(rows) != 1 or rows[0].get("name") not in (original, translated):
            raise ValueError(f"{path}: unexpected salon NPC title for {npc_id}")
        if rows[0].get("name") == original:
            if check:
                raise ValueError(f"{path}: unapplied salon NPC title for {npc_id}")
            rows[0].set("name", translated)
            temporary = path.with_suffix(".xml.tmp")
            tree.write(temporary, encoding="utf-8", xml_declaration=True)
            temporary.replace(path)
        print(f"{filename}.xml: salon NPC {npc_id} title verified")
