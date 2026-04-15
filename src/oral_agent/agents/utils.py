from __future__ import annotations

import re

from oral_agent.state import ConversationState


DURATION_PATTERNS = [
    r"\d+[-到至~]?\d*秒",
    r"\d+[-到至~]?\d*分钟",
    r"\d+天",
    r"\d+周",
    r"\d+个月",
    r"第\d+天",
    r"昨晚",
    r"今天",
    r"最近",
    r"几天",
]

FOLLOWUP_PRIORITY_MATRIX = {
    "symptom_assessment": [
        {"dimension": "症状具体表现", "bucket": "blocking", "priority": 100, "condition": "missing_symptom"},
        {"dimension": "基本病程或触发背景", "bucket": "blocking", "priority": 95, "condition": "missing_symptom_context"},
        {"dimension": "表现和变化趋势", "bucket": "high_impact", "priority": 90, "condition": "needs_pattern_or_manifestation_detail"},
        {"dimension": "治疗或修复背景", "bucket": "high_impact", "priority": 80, "condition": "needs_treatment_context_for_personalized_guidance"},
        {"dimension": "特殊健康背景", "bucket": "high_impact", "priority": 70, "condition": "needs_patient_context_for_personalized_guidance"},
        {"dimension": "持续时间", "bucket": "optional", "priority": 50, "condition": "missing_duration"},
        {"dimension": "诱发场景", "bucket": "optional", "priority": 40, "condition": "missing_trigger"},
        {"dimension": "大致牙位", "bucket": "optional", "priority": 30, "condition": "missing_position"},
    ],
    "treatment_decision": [
        {"dimension": "治疗问题与现有依据", "bucket": "blocking", "priority": 100, "condition": "missing_treatment_decision_core"},
        {"dimension": "症状负担", "bucket": "high_impact", "priority": 90, "condition": "missing_symptom_burden"},
        {"dimension": "检查或拍片依据", "bucket": "high_impact", "priority": 85, "condition": "missing_exam_basis"},
        {"dimension": "特殊健康背景", "bucket": "optional", "priority": 40, "condition": "needs_patient_context_for_personalized_guidance"},
        {"dimension": "患牙位置", "bucket": "optional", "priority": 30, "condition": "missing_position"},
    ],
    "post_op_guidance": [
        {"dimension": "术后时间与治疗类型", "bucket": "blocking", "priority": 100, "condition": "missing_post_op_context"},
        {"dimension": "当前主要表现", "bucket": "blocking", "priority": 95, "condition": "missing_post_op_manifestation"},
        {"dimension": "恢复趋势", "bucket": "high_impact", "priority": 85, "condition": "missing_recovery_trend"},
    ],
    "prevention_or_sensitivity": [
        {"dimension": "主要不适或触发场景", "bucket": "blocking", "priority": 100, "condition": "missing_prevention_core"},
        {"dimension": "症状模式", "bucket": "blocking", "priority": 90, "condition": "missing_prevention_pattern"},
        {"dimension": "修复体或特殊清洁需求", "bucket": "high_impact", "priority": 80, "condition": "needs_device_context_for_personalized_guidance"},
        {"dimension": "是否局限于某颗牙", "bucket": "optional", "priority": 30, "condition": "missing_position"},
    ],
    "unclear_or_non_oral": [
        {"dimension": "是否属于口腔问题", "bucket": "blocking", "priority": 100, "condition": "always_for_unclear"},
    ],
}


def conversation_text(state: ConversationState) -> str:
    messages = state.get("conversation_history", [])
    lines = []
    if state.get("subject_label"):
        lines.append(f"当前咨询对象: {state.get('subject_label', '')}")
    long_term_memory = state.get("long_term_memory", {}) or {}
    if long_term_memory.get("summary"):
        lines.append(f"长程记忆: {long_term_memory.get('summary', '')}")
    for message in messages:
        role = "用户" if message.get("role") == "user" else "系统"
        lines.append(f"{role}: {message.get('content', '')}")
    for observation in state.get("visual_observations", [])[-3:]:
        if observation.get("status") == "ok" and observation.get("visual_summary"):
            lines.append(f"视觉工具: {observation.get('visual_summary', '')}")
    for observation in state.get("knowledge_observations", [])[-2:]:
        if observation.get("status") == "ok" and observation.get("knowledge_summary"):
            lines.append(f"知识工具: {observation.get('knowledge_summary', '')}")
    lines.append(f"用户: {state.get('user_input', '')}")
    return "\n".join(lines[-12:])


def clean_slots(slots: dict[str, str]) -> dict[str, str]:
    cleaned: dict[str, str] = {}
    for key, value in slots.items():
        if isinstance(value, list):
            if value:
                cleaned[key] = "；".join(str(item) for item in value if str(item).strip())
        elif isinstance(value, str) and value.strip():
            cleaned[key] = value.strip()
    return cleaned


def unique_list(items: list[str]) -> list[str]:
    seen: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.append(item)
    return seen


def sanitize_user_facing_text(text: str) -> str:
    text = (text or "").strip()
    if not text:
        return ""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    text = re.sub(r"```(?:json)?|```", "", text)
    text = text.replace("**", "").replace("__", "")
    text = re.sub(r"(?m)^\s*[-*]\s+", "• ", text)
    text = re.sub(r"(?m)^\s*>\s*", "", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"(?<!\*)\*(?!\*)", "", text)
    text = normalize_inferred_attribution(text)
    return text.strip()


def normalize_inferred_attribution(text: str) -> str:
    replacements = [
        (r"根据您提到的", "根据目前整理的信息"),
        (r"根据你提到的", "根据目前整理的信息"),
        (r"您提到的", "目前整理出的"),
        (r"你提到的", "目前整理出的"),
        (r"您提到", "根据目前提供的信息"),
        (r"你提到", "根据目前提供的信息"),
        (r"您说的", "目前提到的"),
        (r"你说的", "目前提到的"),
        (r"您描述的", "根据目前提供的信息"),
        (r"你描述的", "根据目前提供的信息"),
    ]
    for pattern, replacement in replacements:
        text = re.sub(pattern, replacement, text)
    text = re.sub(r"(根据目前提供的信息)[，,]?(.*?)(这个|该|这一|这种)(情况|问题)", r"\1，\2\3\4", text)
    return text


def sanitize_text_list(items: list[str], limit: int | None = None) -> list[str]:
    sanitized = [sanitize_user_facing_text(item) for item in items if sanitize_user_facing_text(item)]
    return sanitized[:limit] if limit is not None else sanitized


def find_first(text: str, patterns: list[str]) -> str:
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(0)
    return ""


def detect_negatives(text: str) -> list[str]:
    negatives = []
    mapping = {
        "无明显龋坏": [r"无明显龋坏", r"没有明显龋坏", r"看不出龋坏"],
        "无肿胀": [r"没有肿", r"无肿胀", r"不肿"],
        "无发热": [r"没有发热", r"无发热", r"不发热"],
        "无明显出血": [r"没有出血", r"无出血", r"不出血"],
        "目前不疼": [r"其实不疼", r"不疼", r"现在不疼"],
    }
    for label, patterns in mapping.items():
        if any(re.search(pattern, text) for pattern in patterns):
            negatives.append(label)
    return negatives


def parse_slots_from_text(user_input: str) -> dict[str, str | list[str]]:
    symptom_keywords = [
        ("敏感", [r"敏感", r"发酸", r"刺激后不舒服", r"碰到就酸", r"冷热刺激疼"]),
        ("疼痛", [r"疼", r"痛", r"隐隐作痛", r"跳痛", r"自发痛"]),
        ("炎症", [r"炎症", r"发炎", r"红肿发炎"]),
        ("肿胀", [r"肿", r"脸肿", r"肿胀"]),
        ("出血", [r"出血", r"渗血"]),
        ("发白", [r"发白", r"白色"]),
        ("异味", [r"异味", r"臭", r"恶臭"]),
        ("松动", [r"松动", r"晃", r"活动"]),
    ]
    trigger_keywords = [
        ("冷刺激", [r"冷水", r"冰", r"冷"]),
        ("热刺激", [r"热水", r"热"]),
        ("酸刺激", [r"酸", r"酸汽水", r"可乐", r"碳酸饮料"]),
        ("甜刺激", [r"甜", r"甜食"]),
        ("咬合刺激", [r"咬", r"咬东西", r"咬合"]),
        ("刷牙刺激", [r"刷牙", r"刷的时候"]),
        ("触碰刺激", [r"碰到", r"按到", r"碰一下"]),
        ("夜间发作", [r"夜间", r"昨晚"]),
    ]
    treatment_contexts = [
        ("拔牙后", [r"拔牙后", r"拔完牙"]),
        ("根管后", [r"根管后", r"做了根管"]),
        ("补牙后", [r"补牙后", r"补过"]),
        ("种植后", [r"种植后", r"种牙后"]),
    ]
    patient_profiles = [
        ("高龄老人", [r"\d{2,3}\s*周?岁", r"老人", r"老年人", r"高龄"]),
        ("儿童", [r"小孩", r"孩子", r"儿童"]),
        ("孕期", [r"孕妇", r"怀孕", r"妊娠"]),
    ]
    oral_devices = [
        ("固定义齿", [r"固定义齿", r"固定桥", r"固定修复"]),
        ("活动义齿", [r"活动义齿", r"活动假牙"]),
        ("种植体", [r"种植牙", r"种植体"]),
        ("正畸装置", [r"牙套", r"托槽", r"保持器"]),
    ]
    position_patterns = [r"左上", r"右上", r"左下", r"右下", r"门牙", r"智齿", r"后槽牙", r"大牙", r"上牙", r"下牙", r"前牙", r"后牙"]
    severity_patterns = [r"[1-9]分", r"轻微", r"明显", r"剧烈", r"越来越重", r"一阵一阵", r"持续"]

    symptoms = [label for label, patterns in symptom_keywords if any(re.search(pattern, user_input) for pattern in patterns)]
    triggers = [label for label, patterns in trigger_keywords if any(re.search(pattern, user_input) for pattern in patterns)]
    treatments = [label for label, patterns in treatment_contexts if any(re.search(pattern, user_input) for pattern in patterns)]
    profiles = [label for label, patterns in patient_profiles if any(re.search(pattern, user_input) for pattern in patterns)]
    devices = [label for label, patterns in oral_devices if any(re.search(pattern, user_input) for pattern in patterns)]

    return {
        "tooth_position": find_first(user_input, position_patterns),
        "symptom": "、".join(symptoms),
        "duration": find_first(user_input, DURATION_PATTERNS),
        "pain_trigger": "、".join(triggers),
        "treatment_history": "、".join(treatments),
        "post_op_context": find_first(user_input, [r"第\d+天", r"术后\d+天", r"拔牙后\d+天", r"种植后\d+天", r"根管后\d+天", r"补牙后\d+天"]) or ("、".join(treatments) if treatments else ""),
        "severity": find_first(user_input, severity_patterns),
        "patient_profile": "、".join(profiles),
        "oral_device": "、".join(devices),
        "swelling": "有肿胀" if re.search(r"肿|肿胀|脸肿", user_input) else "",
        "fever": "有发热" if re.search(r"发热|低热|烧", user_input) else "",
        "bleeding": "有出血" if re.search(r"出血|渗血", user_input) else "",
        "bad_odor": "有异味" if re.search(r"异味|恶臭|臭味", user_input) else "",
        "negatives": detect_negatives(user_input),
    }


def intent_from_text(user_input: str, slots: dict[str, str | list[str]]) -> tuple[str, str]:
    text = user_input.lower()
    if any(keyword in text for keyword in ["拔牙后", "术后", "种植后", "补牙后", "根管后"]):
        return "post_op_guidance", "明确存在术后或治疗后恢复语境。"
    if any(keyword in text for keyword in ["必须做", "要不要拔", "要拔吗", "根管治疗", "值不值得", "要不要做", "治疗方案", "费用"]):
        return "treatment_decision", "用户重点在治疗选择而不是单纯描述症状。"
    if any(keyword in text for keyword in ["怎么护理", "怎么预防", "怎么刷", "抗敏感", "牙膏", "漱口水", "饮食", "习惯", "护理"]):
        return "prevention_or_sensitivity", "用户更关注日常护理、预防或管理方式。"
    if "敏感" in text and not any(keyword in text for keyword in ["肿", "发热", "夜间", "自发痛", "跳痛", "越来越重"]):
        return "prevention_or_sensitivity", "当前更像是在咨询敏感或轻度不适的管理问题。"
    oral_keywords = ["牙", "口腔", "牙龈", "疼", "肿", "出血", "冷热", "拔牙", "种植", "敏感", "酸"]
    if not any(keyword in user_input for keyword in oral_keywords):
        return "unclear_or_non_oral", "当前输入缺少明确的口腔相关信息。"
    return "symptom_assessment", "主要是在描述症状并寻求原因或分诊建议。"


def _build_followup_context(slots: dict[str, str], user_input: str) -> dict[str, bool]:
    asks_for_personalized_guidance = any(
        keyword in user_input for keyword in ["建议", "重点", "怎么办", "怎么护理", "如何处理", "诊疗重点", "保健", "治疗重点"]
    )
    patient_context = bool(slots.get("patient_profile"))
    treatment_context = bool(slots.get("treatment_history") or slots.get("oral_device") or slots.get("post_op_context"))
    risk_signal_context = bool(any(slots.get(key) for key in ["swelling", "fever", "bleeding", "bad_odor"]))
    multiple_symptoms = "、" in slots.get("symptom", "")
    symptom_pattern_context = bool(any(slots.get(key) for key in ["duration", "pain_trigger", "tooth_position"]))
    manifestation_detail_count = sum(1 for key in ["severity", "swelling", "fever", "bleeding", "bad_odor"] if slots.get(key))
    return {
        "asks_for_personalized_guidance": asks_for_personalized_guidance,
        "patient_context": patient_context,
        "treatment_context": treatment_context,
        "risk_signal_context": risk_signal_context,
        "multiple_symptoms": multiple_symptoms,
        "symptom_pattern_context": symptom_pattern_context,
        "has_manifestation_details": manifestation_detail_count >= 2,
    }


def _followup_dimension_text(intent: str, dimension: str) -> str:
    mapping = {
        ("symptom_assessment", "症状具体表现"): "请说明最主要的不适是疼痛、敏感、肿胀还是出血",
        ("symptom_assessment", "基本病程或触发背景"): "这种情况大概持续了多久，通常是在什么情况下更明显，比如进食、刷牙、冷热刺激或咬东西时",
        ("symptom_assessment", "表现和变化趋势"): "目前最明显的异常表现和变化趋势是什么，比如是否伴有出血、肿胀、渗出、疼痛加重或持续异味",
        ("symptom_assessment", "治疗或修复背景"): "近期口内有没有做过治疗，或是否有义齿、修复体等情况，这会影响护理和诊疗重点",
        ("symptom_assessment", "特殊健康背景"): "是否存在高龄、慢病、孕期或其他特殊健康情况，这会影响个体化建议",
        ("symptom_assessment", "持续时间"): "可以补充这种不适持续了多久",
        ("symptom_assessment", "诱发场景"): "可以补充什么情况下更明显，比如进食、刷牙、冷热刺激或咬东西时",
        ("symptom_assessment", "大致牙位"): "如果方便，请补充大致牙位",
        ("treatment_decision", "治疗问题与现有依据"): "请说明医生建议的治疗是什么，以及你目前有哪些症状、检查结果或医生解释",
        ("treatment_decision", "症状负担"): "目前最影响你的症状是什么，比如疼痛强度、持续时间或是否影响进食和休息",
        ("treatment_decision", "检查或拍片依据"): "如果有检查结果、拍片结论或医生给出的判断依据，补充后会更利于评估治疗必要性",
        ("treatment_decision", "特殊健康背景"): "如果存在高龄、慢病、孕期等特殊情况，也可以补充给医生评估治疗风险",
        ("treatment_decision", "患牙位置"): "如果知道患牙位置，也可以补充",
        ("post_op_guidance", "术后时间与治疗类型"): "请说明是做了哪种治疗，以及现在是术后第几天",
        ("post_op_guidance", "当前主要表现"): "请说明现在最主要的表现，比如疼痛、红肿、异味、渗血或发热",
        ("post_op_guidance", "恢复趋势"): "目前恢复是在慢慢好转，还是红肿、疼痛、异味或渗血在加重",
        ("prevention_or_sensitivity", "主要不适或触发场景"): "请说明你最主要的不适，或是什么情况下最容易出现问题",
        ("prevention_or_sensitivity", "症状模式"): "请补充这种情况通常在什么场景下出现，以及会持续多久或有多明显",
        ("prevention_or_sensitivity", "修复体或特殊清洁需求"): "目前口内是否有义齿、修复体或特殊清洁需求，这会影响护理建议",
        ("prevention_or_sensitivity", "是否局限于某颗牙"): "如果能分清是某一颗牙还是一片区域，会更有帮助",
        ("unclear_or_non_oral", "是否属于口腔问题"): "请先说明是否是牙齿、牙龈或术后恢复方面的问题",
    }
    return mapping[(intent, dimension)]


def _rule_triggered(condition: str, slots: dict[str, str], context: dict[str, bool], user_input: str) -> bool:
    if condition == "missing_symptom":
        return not slots.get("symptom")
    if condition == "missing_symptom_context":
        return not any(
            slots.get(key)
            for key in [
                "duration",
                "pain_trigger",
                "tooth_position",
                "severity",
                "swelling",
                "fever",
                "bleeding",
                "bad_odor",
                "post_op_context",
                "visual_summary",
            ]
        )
    if condition == "needs_pattern_or_manifestation_detail":
        return (
            context["asks_for_personalized_guidance"]
            and (context["patient_context"] or context["treatment_context"] or context["risk_signal_context"] or context["multiple_symptoms"])
            and (not context["symptom_pattern_context"] or not context["has_manifestation_details"])
        )
    if condition == "needs_treatment_context_for_personalized_guidance":
        return context["asks_for_personalized_guidance"] and not context["treatment_context"]
    if condition == "needs_patient_context_for_personalized_guidance":
        return context["asks_for_personalized_guidance"] and not context["patient_context"]
    if condition == "missing_duration":
        return not slots.get("duration")
    if condition == "missing_trigger":
        return not slots.get("pain_trigger")
    if condition in {"missing_position", "患牙位置"}:
        return not slots.get("tooth_position")
    if condition == "missing_treatment_decision_core":
        return not (slots.get("treatment_history") or slots.get("symptom") or slots.get("post_op_context"))
    if condition == "missing_symptom_burden":
        return not any(slots.get(key) for key in ["severity", "duration", "pain_trigger"])
    if condition == "missing_exam_basis":
        return not any(keyword in user_input for keyword in ["片", "检查", "医生说", "影像"])
    if condition == "missing_post_op_context":
        return not slots.get("post_op_context")
    if condition == "missing_post_op_manifestation":
        return not slots.get("symptom") and not any(slots.get(key) for key in ["swelling", "fever", "bleeding", "bad_odor", "visual_summary"])
    if condition == "missing_recovery_trend":
        return not any(slots.get(key) for key in ["fever", "bad_odor", "bleeding", "severity"])
    if condition == "missing_prevention_core":
        return not (slots.get("symptom") or slots.get("pain_trigger") or slots.get("visual_summary"))
    if condition == "missing_prevention_pattern":
        return not (slots.get("pain_trigger") or slots.get("duration") or slots.get("severity") or slots.get("visual_summary"))
    if condition == "needs_device_context_for_personalized_guidance":
        return context["asks_for_personalized_guidance"] and (context["treatment_context"] or context["patient_context"]) and not slots.get("treatment_history")
    if condition == "always_for_unclear":
        return True
    return False


def prioritize_followup_gaps(
    intent: str,
    slots: dict[str, str],
    user_input: str,
    followup_history: list[str] | None = None,
) -> tuple[list[str], list[str], list[str], list[dict[str, str | int]]]:
    context = _build_followup_context(slots, user_input)
    rules = FOLLOWUP_PRIORITY_MATRIX.get(intent, [])
    followup_history = followup_history or []
    buckets = {"blocking": [], "high_impact": [], "optional": []}
    applied_rules: list[dict[str, str | int]] = []
    for rule in sorted(rules, key=lambda item: item["priority"], reverse=True):
        if _rule_triggered(rule["condition"], slots, context, user_input):
            if rule["bucket"] != "blocking" and rule["dimension"] in followup_history:
                continue
            text = _followup_dimension_text(intent, rule["dimension"])
            buckets[rule["bucket"]].append(text)
            applied_rules.append(
                {
                    "dimension": rule["dimension"],
                    "bucket": rule["bucket"],
                    "priority": rule["priority"],
                }
            )
    return (
        unique_list(buckets["blocking"])[:2],
        unique_list(buckets["high_impact"])[:2],
        unique_list(buckets["optional"])[:3],
        applied_rules,
    )


def determine_sufficiency(
    intent: str,
    slots: dict[str, str],
    user_input: str = "",
    followup_history: list[str] | None = None,
    subject_followup_prompt: str = "",
) -> tuple[str, list[str], list[str], list[str], list[str], list[dict[str, str]], str]:
    checklist_map = {
        "symptom_assessment": [
            {"dimension": "主要不适", "importance": "判断病变类型的基础", "data_type": "文本"},
            {"dimension": "持续时间", "importance": "区分短暂敏感与进行性炎症", "data_type": "文本"},
            {"dimension": "刺激诱因", "importance": "帮助判断敏感、龋病或牙髓问题", "data_type": "文本"},
            {"dimension": "牙位", "importance": "明确病变部位", "data_type": "文本"},
        ],
        "treatment_decision": [
            {"dimension": "当前治疗问题", "importance": "明确用户在纠结什么治疗", "data_type": "文本"},
            {"dimension": "症状和病史", "importance": "判断治疗决策背景", "data_type": "文本"},
            {"dimension": "既往检查/医生建议", "importance": "影响方案判断", "data_type": "文本"},
        ],
        "post_op_guidance": [
            {"dimension": "术后时间", "importance": "判断是否符合恢复阶段", "data_type": "文本"},
            {"dimension": "当前表现", "importance": "区分正常恢复与并发症", "data_type": "文本"},
            {"dimension": "高风险征象", "importance": "识别感染或急症", "data_type": "文本"},
        ],
        "prevention_or_sensitivity": [
            {"dimension": "刺激类型", "importance": "区分酸蚀与冷热敏感", "data_type": "文本"},
            {"dimension": "疼痛持续时间", "importance": "判断是否只是短暂敏感", "data_type": "文本"},
            {"dimension": "是否局限于单颗牙", "importance": "识别局部病变", "data_type": "文本"},
        ],
        "unclear_or_non_oral": [
            {"dimension": "是否属于口腔问题", "importance": "确定是否进入口腔问诊流程", "data_type": "文本"},
        ],
    }
    followup_history = followup_history or []
    blocking, high_impact, optional, applied_rules = prioritize_followup_gaps(intent, slots, user_input, followup_history)
    selected_followup_dimensions = [rule["dimension"] for rule in applied_rules if rule["bucket"] in {"blocking", "high_impact"}]

    if subject_followup_prompt and not blocking and not followup_history:
        high_impact = unique_list([subject_followup_prompt, *high_impact])[:2]
        selected_followup_dimensions = unique_list(["咨询对象确认", *selected_followup_dimensions])[:3]

    # 如果已经完成过至少一轮非阻断性的补充询问，后续优先收敛到给建议，
    # 避免围绕新的高价值细节继续开启第二轮、第三轮软追问。
    if not blocking and followup_history:
        high_impact = []
        selected_followup_dimensions = [rule["dimension"] for rule in applied_rules if rule["bucket"] == "blocking"]

    if intent == "symptom_assessment":
        sufficient = not blocking
    elif intent == "treatment_decision":
        sufficient = True if not blocking else False
    elif intent == "post_op_guidance":
        sufficient = not blocking
    elif intent == "prevention_or_sensitivity":
        sufficient = not blocking
    else:
        sufficient = False

    sufficiency_status = "sufficient" if sufficient else "insufficient"
    reasoning_summary = "当前关键信息已足以给出保守初步建议。" if sufficient else "当前仍有阻断性信息缺口，需要继续澄清。"
    if sufficient and followup_history and not blocking:
        reasoning_summary = "在前一轮补充后，当前信息已足以先给出保守建议，后续不再继续展开新的非阻断性追问。"
    return (
        sufficiency_status,
        blocking[:2],
        high_impact[:2],
        optional[:3],
        selected_followup_dimensions[:3],
        checklist_map[intent],
        reasoning_summary,
    )


def should_trigger_knowledge_tool(user_input: str, intent: str) -> tuple[bool, str]:
    text = user_input.lower()
    if intent == "treatment_decision":
        return True, "当前问题涉及治疗选择，适合补充专科知识依据。"
    if intent == "symptom_assessment":
        keywords = ["为什么", "是什么", "可能是什么", "适应症", "并发症", "禁忌", "科室", "依据", "原理", "机制"]
        if any(keyword in user_input for keyword in keywords):
            return True, "当前问题带有解释型或依据型诉求，适合调用知识图谱检索。"
    if intent == "post_op_guidance":
        keywords = ["正常吗", "并发症", "为什么", "复诊", "感染", "依据", "机制"]
        if any(keyword in user_input for keyword in keywords):
            return True, "当前术后问题涉及并发症解释或复诊依据，适合补充知识检索。"
    if intent == "prevention_or_sensitivity":
        keywords = ["为什么", "原理", "机制", "如何预防", "适合", "依据"]
        if any(keyword in user_input for keyword in keywords):
            return True, "当前问题需要预防或护理层面的知识解释。"
    return False, ""
