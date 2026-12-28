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
        """点击关卡入口。

        若 use_skip_battle=True，先 OCR 关卡列表页找 "Skip Battle"/"跳过战斗" 文字，
        取 y 坐标与当前关卡行最接近的一条并点击，随后等待结算确认并返回 "skipped"；
        找不到 Skip Battle 文字时回退到原有点击关卡图标逻辑。

        Returns:
            "skipped"  — 已执行跳过战斗并确认结算，调用方无需再战斗
            True       — 正常进入编队界面
            False      — 所有关卡均无法进入
        """
        from module.ocr import ocr as _ocr_engine

        def _find_all_skip_battle_positions(screenshot):
            """在当前截图中找所有含 'Skip Battle' 或 '跳过战斗' 的文字块中心坐标。"""
            ocr_result = _ocr_engine.run(screenshot)
            if not ocr_result.txts or ocr_result.boxes is None:
                return []
            positions = []
            for txt, box in zip(ocr_result.txts, ocr_result.boxes):
                txt_norm = txt.replace(" ", "").lower()
                if "skipbattle" in txt_norm or "跳过战斗" in txt:
                    cx = float((box[0][0] + box[2][0]) / 2)
                    dy = float((box[0][1] + box[2][1]) / 2)
                    positions.append((cx, dy, txt))
            return positions

        for lv_idx, lv in enumerate(level):
            for retry in range(3):
                log.debug(f"{log_prefix}尝试第 {lv_idx + 1} 关 (x={lv[0]}, y={lv[1]}), 第 {retry + 1}/3 次")

                # ---- 策略1：关卡列表页 OCR 找 Skip Battle 按钮（在点击任何入口之前）----
                if cfg.use_skip_battle:
                    if auto.take_screenshot() is None:
                        sleep(0.3)
                        continue
                    skip_positions = _find_all_skip_battle_positions(auto.screenshot)
                    if skip_positions:
                        # 取 y 与当前关卡行最接近的那个
                        best = min(skip_positions, key=lambda p: abs(p[1] - lv[1]))
                        _click_x = int(best[0])
                        _click_y = int(best[1])
                        log.debug(
                            f"{log_prefix}找到 Skip Battle \"{best[2]}\" @ ({_click_x},{_click_y}), "
                            f"lv_y={lv[1]:.1f}"
                        )

                        def _force_fg_click(cx, cy):
                            """前台强制置前 + 去透明 + AttachThreadInput + pyautogui 点击客户区坐标。"""
                            import ctypes
                            import win32gui as _w32gui
                            import win32process as _w32proc
                            import win32api as _w32api
                            import win32con as _w32con
                            from module.automation.input_handlers.input import Input as _FgIn
                            from module.game_and_screen import screen as _scr_fg

                            hwnd = _scr_fg.handle.hwnd
                            # 1. 允许任意进程设置前台
                            ctypes.windll.user32.AllowSetForegroundWindow(-1)
                            # 2. 若最小化则恢复
                            if _scr_fg.handle.isMinimized:
                                _w32gui.ShowWindow(hwnd, 9)   # SW_RESTORE
                                sleep(0.5)
                            # 3. 去除 WS_EX_TRANSPARENT（click-through），防止物理点击穿窗
                            _scr_fg.handle.set_window_transparent(False)
                            # 4. AttachThreadInput 强制置前（绕过 Win10 前台锁）
                            fg_hwnd = _w32gui.GetForegroundWindow()
                            fg_tid = _w32proc.GetWindowThreadProcessId(fg_hwnd)[0]
                            my_tid = _w32api.GetCurrentThreadId()
                            if fg_hwnd != hwnd and fg_tid != my_tid:
                                try:
                                    _w32proc.AttachThreadInput(my_tid, fg_tid, True)
                                    _w32gui.BringWindowToTop(hwnd)
                                    _w32gui.SetForegroundWindow(hwnd)
                                except Exception as _e:
                                    log.debug(f"[Skip fg] AttachThreadInput 失败: {_e}")
                                finally:
                                    try:
                                        _w32proc.AttachThreadInput(my_tid, fg_tid, False)
                                    except Exception:
                                        pass
                            else:
                                try:
                                    _w32gui.SetForegroundWindow(hwnd)
                                except Exception:
                                    pass
                            sleep(1.5)
                            # 5. 记录坐标换算（帮助诊断 DPI 问题）
                            try:
                                client_rect = _scr_fg.handle.rect(True)
                                abs_x = cx + client_rect[0]
                                abs_y = cy + client_rect[1]
                                log.debug(
                                    f"[Skip fg] 客户区({cx},{cy}) → 屏幕({abs_x},{abs_y}), "
                                    f"客户区原点=({client_rect[0]},{client_rect[1]})"
                                )
                            except Exception:
                                pass
                            # 6. pyautogui 物理点击（pos_offset 内部换算）
                            _FgIn().mouse_click(cx, cy)
                            sleep(1.0)

                        # 先用 BackgroundInput（同弹窗内 Enter/连续战斗按钮使用相同路径，已验证）
                        log.debug(f"{log_prefix}BackgroundInput 点击 Skip Battle @ ({_click_x},{_click_y})")
                        auto.mouse_click(_click_x, _click_y)

                        # 验证画面是否变化，最多升级 2 次为前台强制点击
                        _fg_attempted = 0
                        for _attempt in range(3):
                            sleep(1.0)
                            if auto.take_screenshot() is None:
                                sleep(0.3)
                                continue
                            # 结算页命中 → 确认
                            if auto.click_element("battle/clear_rewards_thread_assets.png"):
                                log.debug(f"{log_prefix}第{lv_idx+1}关 Skip Battle 结算已确认（尝试{_attempt+1}）")
                                sleep(0.5)
                                return "skipped"
                            if auto.click_element("battle/battle_finish_confirm_assets.png"):
                                log.debug(f"{log_prefix}第{lv_idx+1}关 Skip Battle 结算确认备选（尝试{_attempt+1}）")
                                sleep(0.5)
                                return "skipped"
                            # 进了编队 → skip 未触发，让策略2处理
                            if auto.find_element("teams/identify_assets.png"):
                                log.debug(f"{log_prefix}Skip Battle 点击后检测到编队界面，回退正常流程")
                                return True
                            # OCR 检测 Skip Battle 是否仍在（画面未变 → 点击未成功）
                            still = _find_all_skip_battle_positions(auto.screenshot)
                            if still and _fg_attempted < 2:
                                _fg_attempted += 1
                                log.debug(
                                    f"{log_prefix}Skip Battle 仍可见，升级前台强制点击 "
                                    f"({_fg_attempted}/2)"
                                )
                                _force_fg_click(_click_x, _click_y)
                            # 若 Skip Battle 消失但结算页未命中，给游戏多点时间
                        # 长等待：等结算页确认
                        for _w in range(60):
                            if auto.take_screenshot() is None:
                                sleep(0.3)
                                continue
                            if auto.click_element("battle/clear_rewards_thread_assets.png"):
                                log.debug(f"{log_prefix}第{lv_idx+1}关 Skip Battle 结算已确认（长等）")
                                sleep(0.5)
                                return "skipped"
                            if auto.click_element("battle/battle_finish_confirm_assets.png"):
                                log.debug(f"{log_prefix}第{lv_idx+1}关 Skip Battle 结算确认备选（长等）")
                                sleep(0.5)
                                return "skipped"
                            if auto.find_element("teams/identify_assets.png"):
                                log.debug(f"{log_prefix}Skip Battle 长等待中检测到编队界面，回退")
                                return True
                            sleep(0.5)
                        log.warning(
                            f"{log_prefix}第{lv_idx+1}关 Skip Battle 结算等待超时，回退策略2"
                        )
                        # 超时不盲返回，回退到策略2（点击关卡图标正常进入）
                    else:
                        log.debug(f"{log_prefix}未找到 Skip Battle 文字，回退策略2")


                # ---- 策略2（回退）：点击关卡图标进入编队 ----
                auto.mouse_click(lv[0], lv[1])
                sleep(1.5)
                auto.mouse_to_blank()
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
