#!/usr/bin/env python3
"""武戏导演 v2.0 成稿机械校验（融合高速攻防编排规则）。

用法：
    python3 scripts/check_prompt.py 稿件.md                                   # 长片中间段（结尾是钩子）
    python3 scripts/check_prompt.py 稿件.md --final --expected-duration 30    # 30秒单篇或长片末段
    python3 scripts/check_prompt.py 稿件.md --short --final --expected-duration 10  # 5–15秒写实短镜
    python3 scripts/check_prompt.py 稿件.md --final --multi-scene             # 原片反推含多场景硬切

检查：字数、段数与严格时间码（秒 00–59）、期望总时长、短镜硬规则（5–15s / 2–5段 / 2–4s）、
开头设计项、逐张参考图用途/描述/唯一背景与形态回引、非空音效与箭头两端、禁用说法、
中英文运镜/变速/动作词泄漏、按来源区分的火花物理红线、液体形状词、线式写法、
旧台词格式、IP专名、镜头朝向、每段开头镜头小字方位、台词外代词、严禁字幕末行精确匹配。
退出码：有必须改的问题时为 1，只有提醒时为 0。
"""
import argparse
import re
import sys
from pathlib import Path

CHAR_LIMIT = 5000
CHAR_FLOOR = 1400
SHORT_CHAR_FLOOR = 280
SUBTITLE_EXACT = "严禁画面生成字幕。"
OLD_ENDING = "落回定型"

# 必须改：会直接生成出问题的说法（出处见 references/lessons.md）
BANNED_PHRASES = [
    # 套路
    "擦鼻尖", "差一毫米", "切断发丝", "离眉心一寸", "双向弹开", "对视再出手", "蓄力停顿", "后仰闪避",
    # 形状类能量：会生成满屏光棒、网格
    "X形", "十字斩", "刀网", "剑网", "刀墙", "剑墙", "刀阵", "剑阵",
    "四面八方",
    # 停住和慢放（统一 v2.0 口径：含中文摄影降速语义）
    "慢动作", "慢慢", "缓推", "定格", "定在", "静止", "持续约", "骤然的寂静",
    "子弹时间", "升格慢放", "画面降速", "极短降速",
    # 化作：会生成一团黑影
    "化作残影", "化作烟雾", "化作一道光",
]

# 抓能量词：绑定能量对象才算必须改（避免误杀“攥住自己的兵器”）
GRASP_ENERGY = re.compile(r"(攥住|攥碎)[^，；。\n]{0,8}(能量|光|火|焰|雷|电|雾|气|剑气|刀光|法力|光球|光柱|电弧)")

# 提醒：要看上下文
WARN_PHRASES = {
    "抓住": "只有抓住能量才要改；抓住自己的兵器、衣物可以",
    "缓缓": "只能用在高潮后那一拍安静里",
    "浮现": "前面必须有触发动作和过程",
    "显出": "前面必须有触发动作和过程",
    "俯视": "确认不是“拉开看全局”的局势图段；巨物斗法的俯视可以",
    "一圈接一圈": "可能生成同心圆；改成“由近到远一路推开”",
    "一圈圈": "可能生成同心圆；改成“由近到远一路推开”",
    "飞出去": "刀光、剑气离开兵器飞出去才要改（会生成满屏光棒）；人被打飞可以",
    "扫出去": "刀光、剑气离开兵器扫出去才要改；人扫出一腿可以",
    "斩向": "刀光远程斩向谁才要改；人持刀斩向对手可以",
}

# 英文运镜/变速术语泄漏：使用 ASCII 边界，解决 Python \b 把相邻汉字视为词字符的问题
ENGLISH_CAMERA_TERMS = re.compile(
    r"(?<![A-Za-z0-9])("
    r"Speed[\s-]+Ramping|Time[\s-]+Ramp|Slow[\s-]+Motion|Whip[\s-]+Pan|Crash[\s-]+Zoom|"
    r"Weapon[\s-]+Macro|Extreme[\s-]+Close[\s-]+up|Rapid[\s-]+Push[\s-]+in|Rapid[\s-]+Pull[\s-]+back|"
    r"Tracking[\s-]+Shot|Low[\s-]+angle[\s-]+Tracking|Orbiting[\s-]+Camera|Over[\s-]+the[\s-]+shoulder|FPV"
    r")(?![A-Za-z0-9])",
    re.IGNORECASE,
)

# 英文动作编排词泄漏：提醒转译成具体中文武术动词
ENGLISH_ACTION_TERMS = re.compile(
    r"(?<![A-Za-z0-9])("
    r"Dash|Clash|Parry|Deflect|Pivot|Drive|Snap|Slam|Recoil|Follow[\s-]+through|Transition[\s-]+Recovery"
    r")(?![A-Za-z0-9])",
    re.IGNORECASE,
)

# 火花/火星/火屑：按事件与材质来源判断（当前分句+前一分句检查，防止后句“下一拍才格挡”误放行）
SPARK_WORD = re.compile(r"火花|火星|火屑")
CONTACT_EVENT = re.compile(r"碰撞|相撞|相接|接触点|相擦|格挡|硬架|刮擦|猛磕|磕碰|砍中|劈中|交击|相磕|磕偏|砸中|劈在|砍在|削向|撞上|拨开|拨偏")
ENERGY_SOURCE = re.compile(r"火焰|赤焰|粉焰|火剑|狐火|雷电|紫雷|赤雷|雷幕|电弧|附魔|法相|剑气|刀光|能量|妖火|黑红电火|火星雨|燃着|燃烧|爆碎|崩解|灰烬")
NON_CONTACT_HINT = re.compile(r"挥刀|挥剑|挥枪|空挥|挥空|破风|落空|擦肩|擦过衣服|擦过衣袖|闪避|脚步")

# 镜头朝向
FACING_SENTENCE = re.compile(r"不做正对镜头的摆拍|侧后方拍")
ALWAYS_BACK = re.compile(r"(始终|全程|全片)[^，；。]{0,8}背对")
ORIENTATION_WARNINGS = [
    (re.compile(r"迎着[^。；，]{0,8}(后退|急退|倒退)|逼近一步[^。；，]{0,8}镜头|镜头被(他|她)[^。；，]{0,8}逼"
                r"|(走|冲|扑|逼)(向|近)镜头|朝镜头(走|冲|扑|逼)"), "镜头在谁对面",
     "交锋时朝镜头来的、把镜头逼退的应该是对手；是主角的话，主角就在朝着镜头出手"),
]

# 开头只写静态样貌，不写设计草稿项
DESIGN_ONLY = ["因果链", "空间关系", "镜头远近", "声音只有", "声音清单", "碰撞分三级"]

# 特效成片体积提醒（保留对实物破口/痕迹的上下文区分提示）
LINE_WORDS = re.compile(r"一线|亮线|细线|白线|斩击线|刃线|口子|一分为二|劈为二|裂成两半|切成两半|切两半")
FINAL_LINE_WORDS = re.compile(r"犁")

# 现代受版权保护的专名（区分通用神话与现代商业IP）
IP_NAMES = ["火尖枪", "混天绫", "风火轮", "乾坤圈", "金箍棒", "黑神话"]
IP_CONTEXT_WARN = ["哪吒", "孙悟空", "二郎神", "敖丙"]

# 液体形状词：避免误杀“一条积水石路”“缠住枪杆的布带”
LIQUID_HEAD = r"(?:河水|墨河|黑河|冰河|大河|江水|海水|河|江|海|墨潮|浪头|水浪|水流|潮水|岩浆)(?![路道桥街巷阶地])"
SHAPE_STRIP = re.compile(rf"(一条|整条|那条|这条)[^，；。\n]{{0,3}}{LIQUID_HEAD}")
SHAPE_BODY = re.compile(r"河身|河头|河尾")
SHAPE_WRAP_LIQUID = re.compile(rf"(裹住|裹起|裹成|包住|包进|缠住|缠上|拧成)[^，；。\n]{{0,6}}{LIQUID_HEAD}")
SHAPE_BA_WRAP_LIQUID = re.compile(rf"把[^，；。\n]{{0,8}}{LIQUID_HEAD}[^，；。\n]{{0,4}}(裹|包住|包进|缠住|缠上|拧成)")

# 称呼：台词引号豁免需由说话动词引出，同时兼容弯/直引号
PRONOUN = re.compile(r"[他她它]")
PRONOUN_SAFE = re.compile(r"其他|其它|吉他")
DIALOGUE_QUOTED = re.compile(
    r"(?:说|道|喝|喊|笑|冷笑|低语|嘶吼|咆哮|轻喝|暴喝|问|骂|答|呢喃|叹|念)[：:，,]?\s*"
    r"(?:“[^”]*”|‘[^’]*’|「[^」]*」|\"[^\"]*\")"
)

# 每段开头镜头小字方位（支持左侧/右侧/侧边等，但只检查该段首条镜头小字句）
CAMERA_SIDE = re.compile(r"侧面|侧后|侧前|左侧|右侧|侧边|身后|肩头|肩背|肩后|背后|背影|背对|侧影|侧下|侧上")
CAMERA_OPENING_CUE = re.compile(r"镜头|机位|远景|全景|中景|近景|特写|仰拍|俯拍")

# 参考图精确解析（完整编号，防止 @图片10 替 @图片1 蒙混过关）
REF_TAG_EXACT = re.compile(r"(?<!\d)@图片(\d+)(?!\d)")
REF_DESC_CLAUSE = re.compile(r"(?<!\d)@图片(\d+)(?!\d)([^。\n]*)")
FORM_REFERENCE = re.compile(r"形态(?:和构图)?参考|构图参考|终焉形态参考")
SCENE_ROLE = re.compile(r"作为[^。，；\n]{0,16}(?:场景|氛围|环境)[^。，；\n]{0,6}参考|的场景是|场景参考")
CHAR_ONLY_LOCK = re.compile(r"只取人物|不取背景|只取外形|只取形态|仅取形态|场景只按|人物(?:身份)?参考")
TEXT_ONLY_SCENE = re.compile(r"场景只按下面的文字|不用任何一张图的背景")

# 同分句否定判断（不跨逗号/分号/句号，且排除“无力/无法”这类伪否定）
NEGATION = re.compile(r"(?<![无没])(?:不是|不写|不会|不用|不要|禁止|没有|别|严禁|无)[^，；。\n]{0,6}$")
FALSE_NEGATION = re.compile(r"(?:无力|无法|不能阻止|没法)[^，；。\n]{0,6}$")

# 时间码解析：严格校验秒字段 00–59，同时也捕获非法秒字段以便报错
TIMECODE_ANY = re.compile(r"【(\d+):(\d{2})\s*[-—–]\s*(\d+):(\d{2})】")
SOUND_LINE = re.compile(r"音效[：:]\s*([^\n]+)")


def split_title(text):
    lines = text.splitlines()
    if lines and (lines[0].startswith("**") or lines[0].startswith("#")):
        return lines[0], "\n".join(lines[1:])
    return "", text


def count_chars(body):
    return len(re.sub(r"\s", "", body))


def context(body, start, end, width=12):
    return body[max(0, start - width):end + width].replace("\n", " ")


def clause_around(body, start):
    left = max(body.rfind(mark, 0, start) for mark in "，。；\n")
    right_candidates = [body.find(mark, start) for mark in "，。；\n"]
    right = min([pos for pos in right_candidates if pos != -1] or [len(body)])
    return body[left + 1:right]


def sentence_around(body, start):
    left = max(body.rfind(mark, 0, start) for mark in "。；\n")
    right_candidates = [body.find(mark, start) for mark in "。；\n"]
    right = min([pos for pos in right_candidates if pos != -1] or [len(body)])
    return body[left + 1:right]


def is_negated(body, start):
    left = max(body.rfind(mark, 0, start) for mark in "，。；\n")
    prefix = body[left + 1:start]
    if FALSE_NEGATION.search(prefix):
        return False
    return bool(NEGATION.search(prefix))


def find_phrases(body, phrases):
    hits = []
    for phrase in phrases:
        for match in re.finditer(re.escape(phrase), body):
            if not is_negated(body, match.start()):
                hits.append((phrase, context(body, match.start(), match.end())))
    return hits


def find_shape_words(body):
    hits = []
    for match in SHAPE_STRIP.finditer(body):
        if not is_negated(body, match.start()):
            hits.append(("一条/整条+液体", context(body, match.start(), match.end())))
    for match in SHAPE_BODY.finditer(body):
        if not is_negated(body, match.start()):
            hits.append((match.group(), context(body, match.start(), match.end())))
    for pat in (SHAPE_WRAP_LIQUID, SHAPE_BA_WRAP_LIQUID):
        for match in pat.finditer(body):
            if not is_negated(body, match.start()):
                hits.append(("液体裹/包/缠", context(body, match.start(), match.end())))
    return hits


def parse_segments(body):
    marks = list(TIMECODE_ANY.finditer(body))
    segments = []
    invalid_marks = []
    for index, mark in enumerate(marks):
        m1, s1, m2, s2 = map(int, mark.groups())
        if s1 >= 60 or s2 >= 60:
            invalid_marks.append(f"时间码秒数非法（必须 00–59）：{mark.group()}")
        start = m1 * 60 + s1
        end = m2 * 60 + s2
        text_end = marks[index + 1].start() if index + 1 < len(marks) else len(body)
        segments.append({"start": start, "end": end, "label": mark.group(), "text": body[mark.start():text_end]})
    return segments, invalid_marks


def check_sound(segment):
    m = SOUND_LINE.search(segment["text"])
    if not m:
        return f"缺音效：{segment['label']}"
    val = m.group(1).strip().rstrip("。；; ")
    if not val:
        return f"音效为空：{segment['label']}"
    if "→" not in val:
        return f"音效缺少“A → B”变化箭头：{segment['label']}（当前：{val}）"
    parts = [p.strip() for p in val.split("→")]
    if len(parts) < 2 or any(not p for p in parts):
        return f"音效箭头两端必须都有具体声音：{segment['label']}（当前：{val}）"
    return None


def check_segments(segments, invalid_marks, short_mode=False, expected_duration=None):
    problems, notes = list(invalid_marks), []
    if not segments:
        return problems + ["没有找到【0:00-0:03】格式的时间码"], notes
    if segments[0]["start"] != 0:
        problems.append(f"第一段不是从0秒开始：{segments[0]['label']}")
    for previous, current in zip(segments, segments[1:]):
        if current["start"] != previous["end"]:
            problems.append(f"时间码不连续：{previous['label']} → {current['label']}")
    for segment in segments:
        length = segment["end"] - segment["start"]
        if length <= 0:
            problems.append(f"时长不对：{segment['label']}")
        elif short_mode and not (2 <= length <= 4):
            problems.append(f"短镜单段时长须为 2–4 秒：{segment['label']}（当前 {length} 秒）")
        elif not short_mode and length > 6:
            notes.append(f"这一段超过6秒：{segment['label']}")
        sound_err = check_sound(segment)
        if sound_err:
            problems.append(sound_err)

    total = segments[-1]["end"]
    count = len(segments)
    if expected_duration is not None and total != expected_duration:
        problems.append(f"总时长 {total} 秒与期望时长 {expected_duration} 秒不符")

    if short_mode:
        if not (5 <= total <= 15):
            problems.append(f"--short 短镜总时长须在 5–15 秒内（当前 {total} 秒）")
        if not (2 <= count <= 5):
            problems.append(f"--short 短镜段数须为 2–5 段（当前 {count} 段）")
    elif total == 30 and count not in (7, 8):
        notes.append(f"30秒写了{count}段，默认8段（内容特别满时7段）")
    return problems, notes


def check_camera_side_opening(segment):
    # 只检查本段开头紧接功能标题后的首条镜头小字句，避免后文“某某身后是竹林”误放行
    after_code = segment["text"][len(segment["label"]):].strip()
    sentences = [s.strip() for s in re.split(r"[。\n]", after_code) if s.strip()]
    if len(sentences) < 2:
        return False
    # sentences[0] 是功能标题；sentences[1] 应为镜头小字
    opening = sentences[1]
    if not CAMERA_OPENING_CUE.search(opening):
        # 兼容极少数标题后第一句即镜头名+冒号+小字（如“超级远景：镜头在……”）
        return False
    return bool(CAMERA_SIDE.search(opening))


def check_references(head_text, segments, multi_scene=False):
    problems, notes = [], []
    unique_nums = sorted(set(REF_TAG_EXACT.findall(head_text)), key=int)
    if not unique_nums:
        return problems, notes

    scene_ref_nums = set()
    form_ref_nums = set()
    char_unlocked_nums = set()

    for num in unique_nums:
        tag = f"@图片{num}"
        clauses = [m.group(2) for m in REF_DESC_CLAUSE.finditer(head_text) if m.group(1) == num]
        joined = "。".join(clauses)
        # 有效描述：@图片N 所在句去空白后至少 10 字，或在开头至少出现 2 次
        max_len = max((len(re.sub(r"[\s，：:；、。]", "", c)) for c in clauses), default=0)
        if max_len < 10 and len(clauses) < 2:
            notes.append(f"{tag} 缺少有效内容描述：在 {tag} 旁写清图里是什么、取什么不取什么")
        if FORM_REFERENCE.search(joined):
            form_ref_nums.add(num)
        elif SCENE_ROLE.search(joined):
            scene_ref_nums.add(num)
        else:
            if not CHAR_ONLY_LOCK.search(joined):
                char_unlocked_nums.add(num)

    # 多图唯一场景背景检查（普通多图只允许 1 个背景来源；原片反推 --multi-scene 允许分场）
    if len(unique_nums) >= 2 and not multi_scene:
        if len(scene_ref_nums) > 1:
            tags = "、".join(f"@图片{n}" for n in sorted(scene_ref_nums, key=int))
            notes.append(f"多图存在多个场景参考（{tags}）：普通单场只保留唯一场景出处，若为原片硬切多场景请加 --multi-scene")
        elif len(scene_ref_nums) == 0 and not TEXT_ONLY_SCENE.search(head_text):
            notes.append(f"开头挂了 {len(unique_nums)} 张参考图，但未定唯一背景出处：请指定一张场景参考图，或写明“场景只按下面的文字”")
        if char_unlocked_nums and not TEXT_ONLY_SCENE.search(head_text):
            tags = "、".join(f"@图片{n}" for n in sorted(char_unlocked_nums, key=int))
            notes.append(f"多图中的 {tags} 建议注明“只取人物/外形，不取背景”，防止中途跳切到人物图背景")

    # 形态参考图正文精确回引检查（完整编号，且不在段落第一句镜头小字里直接切图）
    for num in sorted(form_ref_nums, key=int):
        tag_pat = re.compile(rf"(?<!\d)@图片{num}(?!\d)")
        matched_segs = [seg for seg in segments if tag_pat.search(seg["text"])]
        if not matched_segs:
            problems.append(f"形态参考图 @图片{num} 在正文里没有再@：在它出现的那一段过程终点写“画面正好成了@图片{num}的样子”")
            continue
        for seg in matched_segs:
            after_code = seg["text"][len(seg["label"]):].strip()
            sents = [s.strip() for s in re.split(r"[。\n]", after_code) if s.strip()]
            # 若直接在功能标题或首条镜头小字中 @，容易导致画面瞬间硬切参考图
            opening_slice = "。".join(sents[:2])
            if tag_pat.search(opening_slice):
                notes.append(f"{seg['label']} 在段首/镜头小字就 @图片{num}：会瞬间硬切到该图；请先写演变过程，退到位时再 @")

    return problems, notes


def main():
    parser = argparse.ArgumentParser(description="武戏导演 v2.0 成稿机械校验")
    parser.add_argument("path", type=Path)
    parser.add_argument("--final", action="store_true", help="单篇或长片末段：检查终结段")
    parser.add_argument("--short", action="store_true", help="5–15秒高速短镜精修模式（硬检 5–15s / 2–5段 / 每段2–4s）")
    parser.add_argument("--expected-duration", type=int, default=None, help="校验期望总时长（秒），如 10 / 15 / 30")
    parser.add_argument("--multi-scene", action="store_true", help="原片视频反推含明确多场景硬切，放宽唯一背景提醒")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    title, body = split_title(args.path.read_text(encoding="utf-8"))
    problems, notes = [], []

    chars = count_chars(body)
    floor = SHORT_CHAR_FLOOR if args.short else CHAR_FLOOR
    if chars > CHAR_LIMIT:
        problems.append(f"字数 {chars}，超过 {CHAR_LIMIT}")
    elif chars < floor:
        notes.append(f"字数 {chars}，少于 {floor}")

    segments, invalid_marks = parse_segments(body)
    first_mark = TIMECODE_ANY.search(body)
    head_text = body[:first_mark.start()] if first_mark else body
    if segments:
        for word in DESIGN_ONLY:
            if word in head_text:
                notes.append(f"开头写了「{word}」：这是设计时自己用的，不写进提示词")

    seg_problems, seg_notes = check_segments(
        segments, invalid_marks, short_mode=args.short, expected_duration=args.expected_duration
    )
    problems += seg_problems
    notes += seg_notes

    problems += [f"禁用说法「{p}」：…{c}…" for p, c in find_phrases(body, BANNED_PHRASES)]
    for m in GRASP_ENERGY.finditer(body):
        if not is_negated(body, m.start()):
            problems.append(f"徒手抓能量「{m.group()}」：…{context(body, m.start(), m.end())}…")
    problems += [f"液体形状词「{p}」：…{c}…" for p, c in find_shape_words(body)]
    problems += [f"受版权保护专名「{p}」：…{c}…" for p, c in find_phrases(body, IP_NAMES)]
    for p, c in find_phrases(body, IP_CONTEXT_WARN):
        notes.append(f"知名角色名「{p}」：通用神话可用，若参考现代影视/游戏造型请只写外观：…{c}…")

    for match in ENGLISH_CAMERA_TERMS.finditer(body):
        if not is_negated(body, match.start()):
            notes.append(f"英文运镜/变速术语「{match.group()}」：请翻成带方位词的中文镜头小字或一闪即过闪帧：…{context(body, match.start(), match.end())}…")
    for match in ENGLISH_ACTION_TERMS.finditer(body):
        if not is_negated(body, match.start()):
            notes.append(f"英文动作编排词「{match.group()}」：建议转译为具体中文武术动词：…{context(body, match.start(), match.end())}…")

    # 火花/火星/火屑按分句事件与来源校验（仅回看当前分句及紧邻上一分句，不向后看“下一拍才格挡”）
    for match in SPARK_WORD.finditer(body):
        if is_negated(body, match.start()):
            continue
        clause = clause_around(body, match.start())
        sent = sentence_around(body, match.start())
        sent_start = max(body.rfind(mark, 0, match.start()) for mark in "。；\n") + 1
        upto_spark = body[sent_start:match.end() + 4]
        if ENERGY_SOURCE.search(sent):
            continue
        if CONTACT_EVENT.search(clause):
            continue
        if NON_CONTACT_HINT.search(upto_spark):
            notes.append(f"疑似无接触火花「{match.group()}」：写实金属火花须对应当前碰撞/接触点，附魔粒子请标明能量来源：…{context(body, match.start(), match.end())}…")
        elif not CONTACT_EVENT.search(upto_spark):
            notes.append(f"火花来源不明确「{match.group()}」：请确认是双金属接触点产生，或标明附魔/火焰能量来源：…{context(body, match.start(), match.end())}…")

    if not FACING_SENTENCE.search(body):
        notes.append("没写朝向句：全局补“交锋时男主面朝对手打，镜头多从侧面、侧后方拍，出招时可以露出正脸和侧脸，不做正对镜头的摆拍”")
    if "背对镜头" in head_text:
        problems.append("开头（全局）写了“背对镜头”：整片会都是背影；全局改成朝向句，背影只在需要的段落里写")
    for match in ALWAYS_BACK.finditer(body):
        problems.append(f"写成了始终背对：…{context(body, match.start(), match.end())}…；背影只在需要的段落里写")
    for pattern, label, hint in ORIENTATION_WARNINGS:
        for match in pattern.finditer(body):
            if not is_negated(body, match.start()):
                notes.append(f"{label}「{match.group()}」{hint}：…{context(body, match.start(), match.end())}…")

    # 仅豁免由说话动词引出的台词引号，不豁免普通叙述引号
    stripped = PRONOUN_SAFE.sub("", DIALOGUE_QUOTED.sub("", body))
    pronoun_hits = [context(stripped, m.start(), m.end(), 8) for m in PRONOUN.finditer(stripped)]
    if pronoun_hits:
        sample = "；".join(f"…{c}…" for c in pronoun_hits[:5])
        problems.append(f"代词他／她／它 {len(pronoun_hits)} 处，叙述里每处写名字（男主、巨兽……）：{sample}")

    for segment in segments:
        if not check_camera_side_opening(segment):
            notes.append(f"{segment['label']} 开头镜头小字未写清在主角哪一侧：须在段首镜头小字标明侧面、侧后、左侧、右侧或身后越过肩头")

    ref_problems, ref_notes = check_references(head_text, segments, multi_scene=args.multi_scene)
    problems += ref_problems
    notes += ref_notes

    if "台词（" in body:
        problems.append("旧台词格式「台词（谁，语气）」，改成叙述句：谁 + 怎么说：“……”")

    for phrase, hint in WARN_PHRASES.items():
        for match in re.finditer(re.escape(phrase), body):
            if phrase == "俯视" and "镜头" not in sentence_around(body, match.start()):
                continue
            if is_negated(body, match.start()):
                continue
            notes.append(f"「{phrase}」{hint}：…{context(body, match.start(), match.end())}…")

    for match in LINE_WORDS.finditer(body):
        if not is_negated(body, match.start()):
            notes.append(f"线式写法「{match.group()}」：特效写成团、蓬、片、层、浪，不写成线（实物墙体破口可忽略）：…{context(body, match.start(), match.end())}…")
    if args.final and segments:
        for match in FINAL_LINE_WORDS.finditer(segments[-1]["text"]):
            notes.append(f"终结段「{match.group()}」：终结照天王“镇山一拳”写成成片压下来的相撞和扩散（鞋底犁地可忽略）：…{context(segments[-1]['text'], match.start(), match.end())}…")

    non_empty_lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
    last_line = non_empty_lines[-1] if non_empty_lines else ""
    if last_line != SUBTITLE_EXACT:
        problems.append(f"全文最后一行必须严格等于“{SUBTITLE_EXACT}”（当前：{last_line or '空'}）")
    if OLD_ENDING in body:
        problems.append("写了“最后镜头落回定型”：删掉，它会把视频模型引回开场画面；最后一段写完扩散就结束")

    mode_tag = " [短镜精修]" if args.short else (" [终段]" if args.final else "")
    print(f"稿件：{args.path.name}{mode_tag}  {title.strip('*# ')}")
    print(f"字数：{chars}    段数：{len(segments)}    总时长：{segments[-1]['end'] if segments else 0}秒")
    print(f"\n必须改（{len(problems)}）：")
    for item in problems or ["无"]:
        print(f"  - {item}")
    print(f"\n提醒（{len(notes)}）：")
    for item in notes or ["无"]:
        print(f"  - {item}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
