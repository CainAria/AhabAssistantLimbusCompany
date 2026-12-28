from time import sleep

from module.automation import auto
from module.config import cfg
from module.logger import log


def _prepare_continuous_combat_count(
    combat_count: int,
    log_prefix: str,
    box_position: tuple[int, int] | None = None,
) -> bool:
    if box_position is not None:
        auto.mouse_click(box_position[0], box_position[1])
    else:
        pos = auto.find_element("luxcavation/thread_continuous_combat_show_box.png", threshold=0.85)
        if not pos:
            log.debug(f"{log_prefix}未找到连续战斗设置入口")
            return False
        auto.mouse_click(pos[0], pos[1])

    up_button = None
    for attempt in range(2):
        sleep(0.4 if attempt == 0 else 0.2)
        up_button = auto.find_element(
            "luxcavation/continuous_combat_up_box.png",
            threshold=0.85,
            take_screenshot=True
        )
        if up_button:
            break

    if not up_button:
        log.debug(f"{log_prefix}未找到连续战斗增加按钮")
        return False

    for _ in range(combat_count - 1):
        auto.mouse_click(up_button[0], up_button[1])
        sleep(0.1)

    log.debug(f"{log_prefix}连续战斗次数已设置为 {combat_count} 次")
    return True


def EXP_luxcavation(combat_count: int = 1):
    loop_count = 30
    auto.model = "clam"
    while True:
        # 自动截图
        if auto.take_screenshot() is None:
            continue
        if auto.find_element("teams/identify_assets.png"):
            break
        if (
            auto.find_element("home/first_prompt_assets.png", model="clam")
            and (
                auto.find_element("home/back_assets.png", model="normal")
                or auto.find_element("home/back2_assets.png", model="normal")
            )
            and not auto.find_element("luxcavation/exp_enter.png", threshold=0.85)
        ):
            auto.key_press("esc")
            continue
        if auto.find_element("luxcavation/exp_enter.png", threshold=0.85, take_screenshot=True):
            if level := auto.find_element("luxcavation/exp_enter.png", find_type="image_with_multiple_targets"):
                level = sorted(level, key=lambda x: x[0], reverse=True)
                scale = cfg.set_win_size / 1440
                log.debug(f"经验本检测到 {len(level)} 个关卡入口: {level}")
                for lv_idx, lv in enumerate(level):
                    if combat_count > 1:
                        box_position = (lv[0] + 300 * scale, lv[1] - 450 * scale)
                        if not _prepare_continuous_combat_count(combat_count, "EXP", box_position):
                            log.debug(f"经验本第 {lv_idx + 1} 关连续战斗设置失败，降级尝试下一关")
                            continue

                    select_team = False
                    for retry in range(3):
                        log.debug(f"经验本尝试第 {lv_idx + 1} 关 (x={lv[0]}, y={lv[1]}), 第 {retry + 1}/3 次")
                        auto.mouse_click(lv[0], lv[1])
                        sleep(1)
                        auto.mouse_to_blank()
                        for _ in range(3):
                            if auto.find_element("teams/identify_assets.png", take_screenshot=True) or auto.find_element(
                                "home/first_prompt_assets.png",
                                model="clam",
                                take_screenshot=True,
                            ):
                                log.debug(f"经验本第 {lv_idx + 1} 关点击成功，已进入编队界面")
                                select_team = True
                                break
                        if select_team:
                            break
                    if select_team:
                        break
                    log.debug(f"经验本第 {lv_idx + 1} 关 3 次尝试均未进入编队，降级尝试下一关")
        if auto.click_element("home/luxcavation_assets.png"):
            continue
        if auto.find_element("home/inferno_bus_assets.png") and not auto.find_element("home/luxcavation_assets.png"):
            sleep(1)
            if not auto.find_element("home/luxcavation_assets.png"):
                auto.click_element("home/window_assets.png")
                continue
        if auto.find_element("base/renew_confirm_assets.png", model="clam") and auto.find_element(
            "home/drive_assets.png", model="normal"
        ):
            auto.click_element("base/renew_confirm_assets.png")
            from tasks.base.back_init_menu import back_init_menu

            back_init_menu()
            continue
        if auto.click_element("home/drive_assets.png"):
            sleep(0.5)
            continue
        auto.mouse_to_blank()

        loop_count -= 1
        if loop_count < 20:
            auto.model = "normal"
        if loop_count < 10:
            auto.model = "aggressive"
        if loop_count < 0:
            log.error("无法进入经验本,不能进行下一步,此次经验本无效")
            break


def thread_luxcavation(combat_count: int = 1):
    """进行纽本作战。

    若 cfg.use_skip_battle 开启，点击关卡弹框中的"跳过战斗"按钮，
    等待结算界面确认后返回 "skipped"；调用方应跳过选队/进战/战斗流程。
    正常进入编队时返回 None（原有行为不变）。
    """

    def _click_level_targets(level: list, log_prefix: str):
        """点击关卡入口，等待 Enter/Skip Battle 弹框或编队界面。

        Returns:
            "skipped"  — 已执行跳过战斗并确认结算，调用方无需再战斗
            True       — 正常进入编队界面
            False      — 所有关卡均无法进入
        """
        for lv_idx, lv in enumerate(level):
            for retry in range(3):
                log.debug(f"{log_prefix}尝试第 {lv_idx + 1} 关 (x={lv[0]}, y={lv[1]}), 第 {retry + 1}/3 次")
                auto.mouse_click(lv[0], lv[1])
                sleep(1.5)  # 等待 Enter/Skip Battle overlay 完整渲染
                auto.mouse_to_blank()
                for _ in range(10):
                    if auto.take_screenshot() is None:
                        sleep(0.3)
                        continue
                    # 诊断：打印原始 OCR 识别结果，帮助确认按钮文本是否被正确识别
                    _raw_ocr = auto._run_ocr_for_text()
                    log.debug(f"{log_prefix}overlay OCR 原始结果: {_raw_ocr}")
                    # 优先检测 Enter/Skip Battle 弹框（比编队界面更早出现）
                    # 注意：不能用 find_language_text，它按程序语言过滤中/英文，
                    # 英文客户端下中文关键词永远不命中；这里用 find_text_element 同时匹配两种语言。
                    skip_pos = auto.find_text_element(["跳过战斗", "Skip Battle"])
                    enter_pos = auto.find_text_element(["进入战斗", "Enter Battle", "Enter"])
                    if skip_pos and enter_pos:
                        # 只校验方向：Skip Battle 必须在 Enter 下方（Y 坐标更大）
                        if not (skip_pos[1] > enter_pos[1]):
                            log.debug(f"{log_prefix}OCR 按钮坐标方向异常 skip={skip_pos} enter={enter_pos}，忽略本次")
                            skip_pos = False
                        else:
                            log.debug(f"{log_prefix}OCR 坐标校验通过 skip={skip_pos} enter={enter_pos} gap={skip_pos[1]-enter_pos[1]}px")
                    if skip_pos:
                        if cfg.use_skip_battle:
                            log.debug(f"{log_prefix}第 {lv_idx + 1} 关检测到跳过战斗按钮，执行跳过")
                            auto.mouse_click(skip_pos[0], skip_pos[1])
                            sleep(1)
                            # 等待结算界面并确认
                            for _w in range(30):
                                if auto.take_screenshot() is None:
                                    continue
                                if auto.click_element("battle/battle_finish_confirm_assets.png"):
                                    log.debug(f"{log_prefix}第 {lv_idx + 1} 关跳过战斗结算已确认")
                                    sleep(0.5)
                                    return "skipped"
                                sleep(0.5)
                            log.debug(f"{log_prefix}第 {lv_idx + 1} 关等待结算超时，仍视为跳过")
                            return "skipped"
                        else:
                            # 不跳过：点击进入战斗按钮
                            if not enter_pos:
                                enter_pos = auto.find_text_element(["进入战斗", "Enter Battle", "Enter"])
                            if enter_pos:
                                log.debug(f"{log_prefix}第 {lv_idx + 1} 关找到进入战斗按钮，正常进入")
                                auto.mouse_click(enter_pos[0], enter_pos[1])
                                sleep(1)
                            elif skip_pos:
                                scale = cfg.set_win_size / 1440
                                log.debug(f"{log_prefix}第 {lv_idx + 1} 关未识别到进入战斗文本，按 Skip 按钮上方偏移点击")
                                auto.mouse_click(skip_pos[0], skip_pos[1] - 110 * scale)
                                sleep(1)
                                # 等待编队界面
                                for _e in range(5):
                                    if auto.take_screenshot() is None:
                                        continue
                                    if auto.find_element("teams/identify_assets.png") or auto.find_element(
                                        "home/first_prompt_assets.png", model="clam"
                                    ):
                                        return True
                                    sleep(0.5)
                    if auto.find_element("teams/identify_assets.png", take_screenshot=True) or auto.find_element(
                            "home/first_prompt_assets.png", model="clam", take_screenshot=True
                    ):
                        log.debug(f"{log_prefix}第 {lv_idx + 1} 关点击成功，已进入编队界面")
                        return True
                    sleep(0.3)
            log.debug(f"{log_prefix}第 {lv_idx + 1} 关 3 次尝试均未进入，降级尝试下一关")
        return False

    loop_count = 30
    continuous_combat_set = False
    auto.model = "clam"
    while True:
        # 自动截图
        if auto.take_screenshot() is None:
            continue
        if auto.find_element("teams/identify_assets.png"):
            break
        if (
            auto.find_element("home/first_prompt_assets.png", model="clam")
            and (
                auto.find_element("home/back_assets.png", model="normal")
                or auto.find_element("home/back2_assets.png", model="normal")
            )
            and not auto.find_element("luxcavation/thread_enter_up80_assets.png")
            and not auto.find_element("luxcavation/thread_consume.png")
        ):
            auto.key_press("esc")
            continue
        if thread_enter := auto.find_element("luxcavation/thread_enter_up80_assets.png"):
            scale = cfg.set_win_size / 1440
            # 纽本连战次数框位于外层纺锤卡片，需在进入关卡列表前设置。
            if combat_count > 1 and not continuous_combat_set:
                if not _prepare_continuous_combat_count(combat_count, "Thread"):
                    log.debug("纽本连续战斗设置失败，重新检测")
                    continue
                continuous_combat_set = True
            auto.mouse_click(thread_enter[0], thread_enter[1] + 80 * scale)
            # 关卡列表弹出后光标正停在最下面一行上，悬停变深色会让模板匹配漏掉它；之后的拖动会把光标移回原处。
            auto.mouse_to_blank()
            sleep(0.5)
            if pos := auto.find_element("luxcavation/thread_consume.png", take_screenshot=True):
                if scroll_bar := auto.find_element("luxcavation/thread_scroll_bar.png"):
                    auto.mouse_drag_down(scroll_bar[0], scroll_bar[1], reverse=2)
                else:
                    log.debug("未找到滚动条，通过滑动下滑")
                    auto.mouse_drag_down(pos[0], pos[1], reverse=-2)

                level = auto.find_element(
                    "luxcavation/thread_consume.png",
                    find_type="image_with_multiple_targets",
                    take_screenshot=True,
                )
                # 只识别右半屏幕
                min_x = cfg.set_win_size / 2
                level = sorted([(x, y) for x, y in level if x >= min_x], key=lambda p: p[1], reverse=True)
                if level:
                    log.debug(f"纽本检测到 {len(level)} 个关卡入口: {level}")
                    result = _click_level_targets(level, "纽本")
                    if result == "skipped":
                        return "skipped"
                else:
                    # 处理下方所有关卡未解锁的情况
                    level = None
                    slide_times = 0
                    x = int(1300 * scale)
                    y = int(960 * scale)
                    dy = int(200 * scale)

                    while not level:
                        auto.mouse_drag(x, y, drag_time=0.5, dy=dy)
                        level = auto.find_element(
                            "luxcavation/thread_consume.png",
                            find_type="image_with_multiple_targets",
                            take_screenshot=True,
                        )
                        if level:
                            min_x = cfg.set_win_size / 2
                            level = sorted([(x, y) for x, y in level if x >= min_x], key=lambda p: p[1], reverse=True)
                        else:
                            level = []
                        if level:
                            break
                        slide_times += 1
                        if slide_times > 10:
                            break
                    if not level:
                        continue

                    log.debug(f"纽本(滑动后)检测到 {len(level)} 个关卡入口: {level}")
                    result = _click_level_targets(level, "纽本(滑动后)")
                    if result == "skipped":
                        return "skipped"

            else:
                log.debug("纽本未找到关卡消耗锚点")
            continue
        if auto.click_element("luxcavation/thread_assets.png"):
            sleep(0.5)
            continue
        if auto.click_element("home/luxcavation_assets.png"):
            continue
        if auto.find_element("home/inferno_bus_assets.png") and not auto.find_element("home/luxcavation_assets.png"):
            sleep(1)
            if not auto.find_element("home/luxcavation_assets.png"):
                auto.click_element("home/window_assets.png")
                continue
        if auto.find_element("base/renew_confirm_assets.png", model="clam") and auto.find_element(
            "home/drive_assets.png", model="normal"
        ):
            auto.click_element("base/renew_confirm_assets.png")
            from tasks.base.back_init_menu import back_init_menu

            back_init_menu()
            continue
        if auto.click_element("home/drive_assets.png"):
            sleep(0.5)
            continue
        auto.mouse_to_blank()
        loop_count -= 1
        if loop_count < 20:
            auto.model = "normal"
        if loop_count < 10:
            auto.model = "aggressive"
        if loop_count < 0:
            log.error("无法进入纽本,不能进行下一步,此次纽本无效")
            break
