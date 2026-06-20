#!/usr/bin/env python3
"""
Sokoban (推箱子) - 控制台版推箱子游戏

一个完全基于控制台的推箱子游戏，使用纯 print() 和 input() 实现。
包含 8 个内置关卡、关卡编辑器、分数持久化、排行榜等功能。
"""

import json
import os
import shutil
import sys
import time
from copy import deepcopy

from levels import LEVELS, get_level_count, get_level_data

# ─── ANSI 颜色定义 ────────────────────────────────────────────────────────────

COLOR_RESET = "\033[0m"
COLOR_CYAN = "\033[36m"       # 墙壁
COLOR_YELLOW = "\033[33m"     # 箱子
COLOR_RED = "\033[31m"        # 目标点
COLOR_GREEN = "\033[32m"      # 玩家
COLOR_MAGENTA = "\033[35m"    # 箱子在目标点上
COLOR_BLUE = "\033[34m"       # 地板 / 辅助文字
COLOR_BOLD = "\033[1m"
COLOR_DIM = "\033[2m"
COLOR_WHITE = "\033[37m"
COLOR_BG_BLACK = "\033[40m"

# ─── 常量 ─────────────────────────────────────────────────────────────────────

SCORES_FILE = "scores.json"
CUSTOM_LEVELS_FILE = "custom_levels.json"
LEADERBOARD_SIZE = 5
DEFAULT_DELAY = 0.05  # 每次移动后的延迟（秒）

# ─── 工具函数 ─────────────────────────────────────────────────────────────────


def clear_screen():
    """清除终端屏幕。"""
    os.system("cls" if os.name == "nt" else "clear")


def get_terminal_size():
    """获取终端大小，返回 (列数, 行数)。"""
    return shutil.get_terminal_size(fallback=(80, 24))


def check_terminal_size(board, padding=4):
    """检查终端是否足够大以显示关卡。

    Args:
        board: 棋盘字符串列表
        padding: 额外边距

    Returns:
        (是否足够, 所需宽度, 所需高度)
    """
    cols, rows = get_terminal_size()
    board_width = max(len(row) for row in board) + padding
    board_height = len(board) + 10  # 额外空间给信息行
    return cols >= board_width and rows >= board_height, board_width, board_height


def color_char(ch):
    """根据字符返回带 ANSI 颜色的字符。

    Args:
        ch: 棋盘字符

    Returns:
        带颜色的字符串
    """
    color_map = {
        "#": COLOR_CYAN + "#" + COLOR_RESET,
        "@": COLOR_GREEN + "@" + COLOR_RESET,
        "+": COLOR_GREEN + "+" + COLOR_RESET,
        "$": COLOR_YELLOW + "$" + COLOR_RESET,
        "*": COLOR_MAGENTA + "*" + COLOR_RESET,
        ".": COLOR_RED + "." + COLOR_RESET,
        " ": " ",
    }
    return color_map.get(ch, ch)


def play_sound():
    """播放系统提示音。"""
    print("\a", end="", flush=True)


def format_time(seconds):
    """将秒数格式化为可读的时间字符串。

    Args:
        seconds: 秒数

    Returns:
        格式化的时间字符串
    """
    if seconds < 60:
        return f"{seconds:.0f} 秒"
    minutes = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{minutes} 分 {secs} 秒"


# ─── 关卡类 ───────────────────────────────────────────────────────────────────


class Level:
    """管理单个关卡的棋盘状态、移动逻辑和撤销功能。"""

    def __init__(self, name, difficulty, board_data):
        """初始化关卡。

        Args:
            name: 关卡名称
            difficulty: 难度等级 (1-3)
            board_data: 棋盘字符串列表
        """
        self.name = name
        self.difficulty = difficulty
        self.difficulty_label = {1: "简单", 2: "中等", 3: "困难"}.get(difficulty, "未知")
        self.initial_board = [list(row) for row in board_data]
        self.board = deepcopy(self.initial_board)
        self.height = len(self.board)
        self.width = max(len(row) for row in self.board)

        # 标准化：所有行等宽
        for i in range(self.height):
            while len(self.board[i]) < self.width:
                self.board[i].append(" ")

        self.player_pos = self._find_player()
        self.steps = 0
        self.pushes = 0
        self.undo_stack = []
        self.targets = self._find_targets()
        self.total_boxes = self._count_boxes()

    def _find_player(self):
        """查找玩家位置。

        Returns:
            (行, 列) 元组
        """
        for r in range(self.height):
            for c in range(self.width):
                if self.board[r][c] in ("@", "+"):
                    return (r, c)
        return (0, 0)

    def _find_targets(self):
        """查找所有目标点位置。

        Returns:
            [(行, 列), ...] 列表
        """
        targets = []
        for r in range(self.height):
            for c in range(self.width):
                if self.board[r][c] in (".", "*", "+"):
                    targets.append((r, c))
        return targets

    def _count_boxes(self):
        """统计箱子总数（包括已在目标点上的箱子）。"""
        count = 0
        for r in range(self.height):
            for c in range(self.width):
                if self.board[r][c] in ("$", "*"):
                    count += 1
        return count

    def _save_state(self):
        """保存当前状态到撤销栈。"""
        board_copy = ["".join(row) for row in self.board]
        self.undo_stack.append((board_copy, self.steps, self.pushes))

    def move(self, dr, dc):
        """尝试移动玩家。

        Args:
            dr: 行方向变化 (-1, 0, 1)
            dc: 列方向变化 (-1, 0, 1)

        Returns:
            (是否成功移动, 是否推动了箱子, 是否完成)
        """
        r, c = self.player_pos
        nr, nc = r + dr, c + dc

        # 检查边界
        if not (0 <= nr < self.height and 0 <= nc < self.width):
            return False, False, False

        target_cell = self.board[nr][nc]

        # 撞墙
        if target_cell == "#":
            return False, False, False

        pushed_box = False

        # 推箱子
        if target_cell in ("$", "*"):
            nnr, nnc = nr + dr, nc + dc
            if not (0 <= nnr < self.height and 0 <= nnc < self.width):
                return False, False, False
            next_cell = self.board[nnr][nnc]
            if next_cell in ("#", "$", "*"):
                return False, False, False

            # 保存状态用于撤销
            self._save_state()

            # 移动箱子
            if next_cell == ".":
                self.board[nnr][nnc] = "*"
            else:
                self.board[nnr][nnc] = "$"

            pushed_box = True
            self.pushes += 1
        else:
            # 普通移动，保存状态
            self._save_state()

        # 移动玩家
        old_cell = self.board[r][c]
        if old_cell == "+":
            self.board[r][c] = "."
        else:
            self.board[r][c] = " "

        new_player_cell = self.board[nr][nc]
        if new_player_cell == ".":
            self.board[nr][nc] = "+"
        elif new_player_cell == "*":
            self.board[nr][nc] = "+"
            # 这种情况不应该发生（玩家不能站在箱子上），但以防万一
        else:
            self.board[nr][nc] = "@"

        self.player_pos = (nr, nc)
        self.steps += 1

        # 检查是否完成
        completed = self.is_complete()

        return True, pushed_box, completed

    def undo(self):
        """撤销上一步操作。

        Returns:
            是否成功撤销
        """
        if not self.undo_stack:
            return False

        board_state, steps, pushes = self.undo_stack.pop()
        self.board = [list(row) for row in board_state]
        self.steps = steps
        self.pushes = pushes
        self.player_pos = self._find_player()
        return True

    def reset(self):
        """重置关卡到初始状态。"""
        self.board = deepcopy(self.initial_board)
        self.player_pos = self._find_player()
        self.steps = 0
        self.pushes = 0
        self.undo_stack.clear()

    def is_complete(self):
        """检查是否所有箱子都在目标点上。

        Returns:
            是否完成
        """
        for r in range(self.height):
            for c in range(self.width):
                if self.board[r][c] == "$":
                    return False
        return True

    def get_board_display(self):
        """获取带颜色的棋盘显示字符串列表。"""
        display = []
        for row in self.board:
            display.append("".join(color_char(ch) for ch in row))
        return display

    def get_board_string(self):
        """获取纯文本棋盘字符串列表（用于保存/测试）。"""
        return ["".join(row) for row in self.board]

    def get_info(self):
        """获取关卡信息字符串。"""
        difficulty_colors = {1: COLOR_GREEN, 2: COLOR_YELLOW, 3: COLOR_RED}
        diff_color = difficulty_colors.get(self.difficulty, COLOR_WHITE)
        return (
            f"{COLOR_BOLD}{self.name}{COLOR_RESET}  "
            f"难度: {diff_color}{self.difficulty_label}{COLOR_RESET}  "
            f"步数: {COLOR_GREEN}{self.steps}{COLOR_RESET}  "
            f"推箱: {COLOR_YELLOW}{self.pushes}{COLOR_RESET}"
        )


# ─── 分数管理 ─────────────────────────────────────────────────────────────────


class ScoreManager:
    """管理分数的加载、保存和排行榜。"""

    def __init__(self, filename=SCORES_FILE):
        """初始化分数管理器。

        Args:
            filename: 分数文件路径
        """
        self.filename = filename
        self.scores = {}  # {level_index: best_pushes}
        self.load()

    def load(self):
        """从文件加载分数。"""
        if os.path.exists(self.filename):
            try:
                with open(self.filename, "r", encoding="utf-8") as f:
                    self.scores = json.load(f)
                # 确保键是整数
                self.scores = {int(k): v for k, v in self.scores.items()}
            except (json.JSONDecodeError, ValueError):
                self.scores = {}

    def save(self):
        """保存分数到文件。"""
        with open(self.filename, "w", encoding="utf-8") as f:
            json.dump(self.scores, f, ensure_ascii=False, indent=2)

    def get_best(self, level_index):
        """获取关卡的最佳分数（最少推箱次数）。

        Args:
            level_index: 关卡索引

        Returns:
            最佳推箱次数，如果没有记录则返回 None
        """
        return self.scores.get(str(level_index)) or self.scores.get(level_index)

    def update(self, level_index, pushes):
        """更新关卡分数。

        Args:
            level_index: 关卡索引
            pushes: 本次推箱次数

        Returns:
            (是否新纪录, 是否更新最佳)
        """
        key = str(level_index)
        current_best = self.scores.get(key) or self.scores.get(level_index)

        if current_best is None:
            self.scores[key] = pushes
            self.save()
            return True, True

        if pushes < current_best:
            self.scores[key] = pushes
            self.save()
            return True, True

        return False, False

    def get_leaderboard(self):
        """获取所有关卡中推箱次数最少的 TOP 5 排行榜。

        Returns:
            [(排名, 关卡名称, 推箱次数), ...]
        """
        entries = []
        for idx_key, pushes in self.scores.items():
            try:
                idx = int(idx_key)
                level_data = get_level_data(idx)
                if level_data:
                    name = level_data[0]
                    entries.append((name, pushes))
            except (ValueError, IndexError):
                continue

        entries.sort(key=lambda x: x[1])
        result = []
        for rank, (name, pushes) in enumerate(entries[:LEADERBOARD_SIZE], 1):
            result.append((rank, name, pushes))
        return result


# ─── 游戏主类 ─────────────────────────────────────────────────────────────────


class Game:
    """推箱子游戏主类，管理菜单、游戏循环和所有交互。"""

    def __init__(self):
        """初始化游戏。"""
        self.score_manager = ScoreManager()
        self.current_level_index = 0
        self.level = None
        self.sound_enabled = True
        self.delay = DEFAULT_DELAY
        self.paused = False
        self.custom_levels = []
        self._load_custom_levels()

    def _load_custom_levels(self):
        """加载自定义关卡。"""
        if os.path.exists(CUSTOM_LEVELS_FILE):
            try:
                with open(CUSTOM_LEVELS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                for item in data:
                    self.custom_levels.append(
                        (item["name"], item.get("difficulty", 2), item["board"])
                    )
            except (json.JSONDecodeError, KeyError):
                pass

    def _save_custom_levels(self):
        """保存自定义关卡到文件。"""
        data = []
        for name, difficulty, board in self.custom_levels:
            data.append({"name": name, "difficulty": difficulty, "board": board})
        with open(CUSTOM_LEVELS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def _get_all_levels(self):
        """获取所有关卡（内置 + 自定义）。"""
        all_levels = list(LEVELS)
        all_levels.extend(self.custom_levels)
        return all_levels

    def _get_level(self, index):
        """获取关卡数据，支持内置和自定义关卡。

        Args:
            index: 关卡索引

        Returns:
            (名称, 难度, 棋盘) 元组，或 None
        """
        builtin_count = get_level_count()
        if index < builtin_count:
            return get_level_data(index)
        else:
            custom_idx = index - builtin_count
            if 0 <= custom_idx < len(self.custom_levels):
                return self.custom_levels[custom_idx]
        return None

    # ─── 菜单 ─────────────────────────────────────────────────────────────

    def show_main_menu(self):
        """显示主菜单并返回选择。

        Returns:
            用户选择的选项编号 (1-4)
        """
        clear_screen()
        print(f"{COLOR_BOLD}{COLOR_CYAN}{'=' * 50}{COLOR_RESET}")
        print(f"{COLOR_BOLD}{COLOR_GREEN}    推 箱 子  (Sokoban){COLOR_RESET}")
        print(f"{COLOR_BOLD}{COLOR_CYAN}{'=' * 50}{COLOR_RESET}")
        print()
        print(f"  {COLOR_BOLD}1.{COLOR_RESET} 开始游戏")
        print(f"  {COLOR_BOLD}2.{COLOR_RESET} 选择关卡")
        print(f"  {COLOR_BOLD}3.{COLOR_RESET} 查看排行榜")
        print(f"  {COLOR_BOLD}4.{COLOR_RESET} 退出游戏")
        print()
        print(f"{COLOR_DIM}──────────────────────────────────────────────────{COLOR_RESET}")
        print(f"  当前关卡: {COLOR_BOLD}{self._get_level_name(self.current_level_index)}{COLOR_RESET}")
        if self.level:
            print(f"  步数: {self.level.steps}  推箱: {self.level.pushes}")
        print()
        return self._get_choice("请输入选项 [1-4]: ", 1, 4)

    def show_level_select(self):
        """显示关卡选择菜单。"""
        clear_screen()
        all_levels = self._get_all_levels()
        print(f"{COLOR_BOLD}{COLOR_CYAN}{'=' * 50}{COLOR_RESET}")
        print(f"{COLOR_BOLD}    关 卡 选 择{COLOR_RESET}")
        print(f"{COLOR_BOLD}{COLOR_CYAN}{'=' * 50}{COLOR_RESET}")
        print()
        print(f"  {'编号':<4} {'名称':<16} {'难度':<8} {'最佳推箱':<10}")
        print(f"  {'─' * 40}")
        for i, (name, difficulty, _) in enumerate(all_levels):
            diff_label = {1: "简单", 2: "中等", 3: "困难"}.get(difficulty, "未知")
            diff_color = {1: COLOR_GREEN, 2: COLOR_YELLOW, 3: COLOR_RED}.get(
                difficulty, COLOR_WHITE
            )
            best = self.score_manager.get_best(i)
            best_str = f"{best} 次" if best is not None else "─"
            marker = f"{COLOR_GREEN}▶{COLOR_RESET} " if i == self.current_level_index else "  "
            print(
                f"  {marker}{i + 1:<2}  {name:<16} "
                f"{diff_color}{diff_label:<8}{COLOR_RESET} "
                f"{best_str:<10}"
            )
        print()
        print(f"  {COLOR_DIM}按 {COLOR_BOLD}e{COLOR_DIM} 进入关卡编辑器{COLOR_RESET}")
        print(f"  {COLOR_DIM}按 {COLOR_BOLD}q{COLOR_DIM} 返回主菜单{COLOR_RESET}")
        print()

        choice = input(f"  请输入关卡编号 (1-{len(all_levels)}) 或 e/q: ").strip().lower()

        if choice == "q":
            return None
        if choice == "e":
            self.editor_mode()
            return None

        try:
            idx = int(choice) - 1
            if 0 <= idx < len(all_levels):
                self.current_level_index = idx
                return idx
            else:
                print(f"\n  {COLOR_RED}无效编号！{COLOR_RESET}")
                time.sleep(1)
                return None
        except ValueError:
            print(f"\n  {COLOR_RED}无效输入！{COLOR_RESET}")
            time.sleep(1)
            return None

    def show_leaderboard(self):
        """显示排行榜。"""
        clear_screen()
        print(f"{COLOR_BOLD}{COLOR_CYAN}{'=' * 50}{COLOR_RESET}")
        print(f"{COLOR_BOLD}    排 行 榜  (TOP {LEADERBOARD_SIZE}){COLOR_RESET}")
        print(f"{COLOR_BOLD}{COLOR_CYAN}{'=' * 50}{COLOR_RESET}")
        print()

        leaderboard = self.score_manager.get_leaderboard()
        if not leaderboard:
            print(f"  {COLOR_DIM}暂无记录，快去挑战吧！{COLOR_RESET}")
        else:
            print(f"  {'排名':<6} {'关卡':<20} {'推箱次数':<10}")
            print(f"  {'─' * 36}")
            medals = {1: "🥇", 2: "🥈", 3: "🥉"}
            for rank, name, pushes in leaderboard:
                medal = medals.get(rank, f"  {rank}")
                print(f"  {medal:<6} {name:<20} {COLOR_YELLOW}{pushes}{COLOR_RESET} 次")
        print()
        input(f"  按 Enter 返回主菜单...")

    # ─── 游戏循环 ─────────────────────────────────────────────────────────

    def start_game(self, level_index=None):
        """开始游戏。

        Args:
            level_index: 关卡索引，None 则使用当前关卡
        """
        if level_index is not None:
            self.current_level_index = level_index

        level_data = self._get_level(self.current_level_index)
        if level_data is None:
            print(f"\n  {COLOR_RED}关卡数据无效！{COLOR_RESET}")
            time.sleep(1)
            return

        name, difficulty, board_data = level_data
        self.level = Level(name, difficulty, board_data)

        # 检查终端大小
        enough, need_w, need_h = check_terminal_size(board_data)
        if not enough:
            cols, rows = get_terminal_size()
            print(f"\n  {COLOR_YELLOW}⚠ 警告：终端窗口可能太小！{COLOR_RESET}")
            print(f"  当前: {cols}x{rows}  推荐: {need_w}x{need_h}")
            cont = input(f"  按 Enter 继续，按 q 返回: ").strip().lower()
            if cont == "q":
                return

        self.game_loop()

    def game_loop(self):
        """游戏主循环。"""
        while True:
            clear_screen()
            self._render_game()

            if self.paused:
                self._show_pause_overlay()
                key = self._get_key()
                if key == "p":
                    self.paused = False
                continue

            key = self._get_key()

            if key == "q":
                return  # 返回主菜单
            elif key == "p":
                self.paused = True
                continue
            elif key == "u":
                if self.level.undo():
                    if self.sound_enabled:
                        play_sound()
                continue
            elif key == "r":
                self.level.reset()
                continue
            elif key == "s":
                self.sound_enabled = not self.sound_enabled
                continue
            elif key == "h" or key == "?":
                self.show_help()
                continue
            elif key == "+" or key == "=":
                self.delay = min(self.delay + 0.02, 0.5)
                continue
            elif key == "-" or key == "_":
                self.delay = max(self.delay - 0.02, 0.0)
                continue
            elif key in ("w", "k"):
                moved, pushed, completed = self.level.move(-1, 0)
            elif key in ("s", "j"):
                moved, pushed, completed = self.level.move(1, 0)
            elif key in ("a", "h"):
                moved, pushed, completed = self.level.move(0, -1)
            elif key in ("d", "l"):
                moved, pushed, completed = self.level.move(0, 1)
            else:
                continue

            if moved:
                if pushed and self.sound_enabled:
                    play_sound()

                if completed:
                    self._on_level_complete()
                    return

                if self.delay > 0:
                    time.sleep(self.delay)

    def _render_game(self):
        """渲染游戏画面。"""
        # 标题
        print(f"{COLOR_BOLD}{COLOR_CYAN}{'=' * 50}{COLOR_RESET}")
        print(f"  {self.level.get_info()}")
        print(f"{COLOR_BOLD}{COLOR_CYAN}{'=' * 50}{COLOR_RESET}")
        print()

        # 棋盘
        display = self.level.get_board_display()
        for row in display:
            print(f"  {row}")

        print()
        print(f"{COLOR_DIM}──────────────────────────────────────────────────{COLOR_RESET}")

        # 控制提示
        sound_status = f"{COLOR_GREEN}开{COLOR_RESET}" if self.sound_enabled else f"{COLOR_RED}关{COLOR_RESET}"
        print(
            f"  音效: {sound_status}  "
            f"速度: {COLOR_BLUE}{self.delay * 100:.0f}%{COLOR_RESET}  "
            f"步数: {COLOR_GREEN}{self.level.steps}{COLOR_RESET}  "
            f"推箱: {COLOR_YELLOW}{self.level.pushes}{COLOR_RESET}"
        )
        print(
            f"  {COLOR_DIM}WASD/HJKL 移动 | u撤销 | r重置 | p暂停 | "
            f"s音效 | h帮助 | q退出{COLOR_RESET}"
        )

    def _show_pause_overlay(self):
        """显示暂停覆盖层。"""
        print()
        print(f"  {COLOR_BOLD}{COLOR_CYAN}{'─' * 30}{COLOR_RESET}")
        print(f"  {COLOR_BOLD}{COLOR_GREEN}      ⏸ 游 戏 暂 停{COLOR_RESET}")
        print(f"  {COLOR_BOLD}{COLOR_CYAN}{'─' * 30}{COLOR_RESET}")
        print(f"  {COLOR_DIM}按 {COLOR_BOLD}p{COLOR_DIM} 继续游戏{COLOR_RESET}")
        print(f"  {COLOR_DIM}按 {COLOR_BOLD}q{COLOR_DIM} 返回菜单{COLOR_RESET}")
        print(f"  {COLOR_BOLD}{COLOR_CYAN}{'─' * 30}{COLOR_RESET}")

    def _get_key(self):
        """获取用户按键输入。

        使用 input() 读取一行输入，取第一个字符。
        支持 WASD/HJKL 和箭头键。

        Returns:
            按键字符
        """
        try:
            raw = input()
            if not raw:
                return ""
            key = raw.strip().lower()
            # Handle arrow keys (escape sequences)
            if raw.startswith("\x1b"):
                # Arrow keys: \x1b[A (up), \x1b[B (down), \x1b[C (right), \x1b[D (left)
                if len(raw) >= 3:
                    seq = raw[2]
                    if seq == "A":
                        return "w"  # Up
                    elif seq == "B":
                        return "s"  # Down
                    elif seq == "C":
                        return "d"  # Right
                    elif seq == "D":
                        return "a"  # Left
                return ""
            return key
        except (EOFError, KeyboardInterrupt):
            return "q"

    def _get_choice(self, prompt, min_val, max_val):
        """获取用户的选择。

        Args:
            prompt: 提示信息
            min_val: 最小值
            max_val: 最大值

        Returns:
            用户选择的值
        """
        while True:
            try:
                choice = input(f"  {prompt}").strip()
                if not choice:
                    continue
                val = int(choice)
                if min_val <= val <= max_val:
                    return val
                print(f"  {COLOR_RED}请输入 {min_val}-{max_val} 之间的数字！{COLOR_RESET}")
            except ValueError:
                print(f"  {COLOR_RED}无效输入！{COLOR_RESET}")

    def _get_level_name(self, index):
        """获取关卡名称。"""
        level_data = self._get_level(index)
        if level_data:
            return level_data[0]
        return "未知关卡"

    def _on_level_complete(self):
        """关卡完成时的处理。"""
        self._celebration_animation()

        pushes = self.level.pushes
        is_new, is_best = self.score_manager.update(self.current_level_index, pushes)

        clear_screen()
        print(f"{COLOR_BOLD}{COLOR_GREEN}{'=' * 50}{COLOR_RESET}")
        print(f"{COLOR_BOLD}{COLOR_GREEN}    🎉 恭喜通关！🎉{COLOR_RESET}")
        print(f"{COLOR_BOLD}{COLOR_GREEN}{'=' * 50}{COLOR_RESET}")
        print()
        print(f"  关卡: {COLOR_BOLD}{self.level.name}{COLOR_RESET}")
        print(f"  总步数: {COLOR_GREEN}{self.level.steps}{COLOR_RESET}")
        print(f"  推箱次数: {COLOR_YELLOW}{pushes}{COLOR_RESET}")
        print()

        if is_new:
            print(f"  {COLOR_MAGENTA}⭐ 首次通关记录已保存！{COLOR_RESET}")
        elif is_best:
            best = self.score_manager.get_best(self.current_level_index)
            print(f"  {COLOR_MAGENTA}🏆 新纪录！最佳推箱次数: {best}{COLOR_RESET}")
        else:
            best = self.score_manager.get_best(self.current_level_index)
            print(f"  最佳推箱记录: {COLOR_YELLOW}{best}{COLOR_RESET} 次")

        # 显示排行榜
        leaderboard = self.score_manager.get_leaderboard()
        if leaderboard:
            print()
            print(f"  {COLOR_BOLD}🏅 历史排行榜 TOP {LEADERBOARD_SIZE}{COLOR_RESET}")
            print(f"  {'─' * 30}")
            medals = {1: "🥇", 2: "🥈", 3: "🥉"}
            for rank, name, p in leaderboard:
                medal = medals.get(rank, f"  {rank}")
                print(f"  {medal}  {name:<16}  {COLOR_YELLOW}{p}{COLOR_RESET} 次")

        print()
        input(f"  按 Enter 返回主菜单...")

    def _celebration_animation(self):
        """通关庆祝动画。"""
        if self.sound_enabled:
            play_sound()
            time.sleep(0.2)
            play_sound()
            time.sleep(0.2)
            play_sound()

        frames = [
            [
                "    🎉  🎊  🎉  🎊  🎉    ",
                "                            ",
                "      🏆 通关！🏆         ",
                "                            ",
                "    🎉  🎊  🎉  🎊  🎉    ",
            ],
            [
                "    ✨  ⭐  ✨  ⭐  ✨    ",
                "                            ",
                "      🏆 通关！🏆         ",
                "                            ",
                "    ✨  ⭐  ✨  ⭐  ✨    ",
            ],
        ]

        for _ in range(3):
            for frame in frames:
                clear_screen()
                print(f"\n\n{COLOR_BOLD}{COLOR_GREEN}")
                for line in frame:
                    print(f"        {line}")
                print(COLOR_RESET)
                time.sleep(0.3)

    # ─── 帮助 ─────────────────────────────────────────────────────────────

    def show_help(self):
        """显示帮助屏幕。"""
        clear_screen()
        print(f"{COLOR_BOLD}{COLOR_CYAN}{'=' * 50}{COLOR_RESET}")
        print(f"{COLOR_BOLD}    帮 助 指 南{COLOR_RESET}")
        print(f"{COLOR_BOLD}{COLOR_CYAN}{'=' * 50}{COLOR_RESET}")
        print()
        print(f"  {COLOR_BOLD}游戏目标:{COLOR_RESET}")
        print(f"    将所有箱子推到目标点上即可过关。")
        print()
        print(f"  {COLOR_BOLD}棋盘符号:{COLOR_RESET}")
        print(f"    {COLOR_CYAN}#{COLOR_RESET} = 墙壁    {COLOR_YELLOW}${COLOR_RESET} = 箱子    {COLOR_RED}.{COLOR_RESET} = 目标点")
        print(f"    {COLOR_GREEN}@{COLOR_RESET} = 玩家    {COLOR_MAGENTA}*{COLOR_RESET} = 箱子在目标点上")
        print(f"    {COLOR_GREEN}+{COLOR_RESET} = 玩家在目标点上")
        print()
        print(f"  {COLOR_BOLD}操作控制:{COLOR_RESET}")
        print(f"    {'W / K':<12} 上移")
        print(f"    {'S / J':<12} 下移")
        print(f"    {'A / H':<12} 左移")
        print(f"    {'D / L':<12} 右移")
        print(f"    {'U':<12} 撤销上一步")
        print(f"    {'R':<12} 重置关卡")
        print(f"    {'P':<12} 暂停/继续")
        print(f"    {'S':<12} 开关音效")
        print(f"    {'+ / -':<12} 调整速度")
        print(f"    {'H / ?':<12} 显示此帮助")
        print(f"    {'Q':<12} 返回菜单")
        print()
        print(f"  {COLOR_BOLD}计分规则:{COLOR_RESET}")
        print(f"    系统记录每个关卡的最少推箱次数。")
        print(f"    推箱次数越少，排名越高。")
        print()
        input(f"  按 Enter 返回游戏...")

    # ─── 关卡编辑器 ───────────────────────────────────────────────────────

    def editor_mode(self):
        """关卡编辑器模式。"""
        clear_screen()
        print(f"{COLOR_BOLD}{COLOR_CYAN}{'=' * 50}{COLOR_RESET}")
        print(f"{COLOR_BOLD}    关 卡 编 辑 器{COLOR_RESET}")
        print(f"{COLOR_BOLD}{COLOR_CYAN}{'=' * 50}{COLOR_RESET}")
        print()
        print(f"  使用方向键/WASD 移动光标")
        print(f"  按键放置元素:")
        print(f"    {COLOR_CYAN}#{COLOR_RESET} = 墙壁    {COLOR_YELLOW}${COLOR_RESET} = 箱子")
        print(f"    {COLOR_RED}.{COLOR_RESET} = 目标点  {COLOR_GREEN}@{COLOR_RESET} = 玩家")
        print(f"    空格 = 清除    s = 保存    q = 退出")
        print()

        # 初始化编辑器
        editor_width = 10
        editor_height = 10
        grid = [[" " for _ in range(editor_width)] for _ in range(editor_height)]
        cursor_r, cursor_c = 0, 0

        while True:
            clear_screen()
            print(f"{COLOR_BOLD}{COLOR_CYAN}{'=' * 50}{COLOR_RESET}")
            print(f"{COLOR_BOLD}    关 卡 编 辑 器{COLOR_RESET}")
            print(f"{COLOR_BOLD}{COLOR_CYAN}{'=' * 50}{COLOR_RESET}")
            print(f"  光标位置: ({cursor_r + 1}, {cursor_c + 1})")
            print()

            # 显示网格
            for r in range(editor_height):
                line = "  "
                for c in range(editor_width):
                    if r == cursor_r and c == cursor_c:
                        # 光标位置高亮
                        ch = grid[r][c]
                        if ch == " ":
                            line += f"{COLOR_BOLD}{COLOR_WHITE}[ ]{COLOR_RESET}"
                        else:
                            line += f"{COLOR_BOLD}{COLOR_MAGENTA}[{color_char(ch)}]{COLOR_RESET}"
                    else:
                        line += " " + color_char(grid[r][c]) + " "
                print(line)

            print()
            print(f"  WASD/HJKL 移动光标  |  # 墙壁  $ 箱子  . 目标  @ 玩家  空格 清除")
            print(f"  s = 保存并退出      |  q = 不保存退出")
            print()

            key = input("  > ").strip().lower()
            if not key:
                continue

            key = key[0]

            if key == "q":
                return
            elif key == "s":
                # 验证并保存
                result = self._save_editor_level(grid)
                if result:
                    print(f"\n  {COLOR_GREEN}✓ 关卡已保存！{COLOR_RESET}")
                    time.sleep(1)
                    return
                else:
                    print(f"\n  {COLOR_RED}✗ 保存失败！请确保有且仅有一个玩家、至少一个箱子和一个目标点。{COLOR_RESET}")
                    time.sleep(2)
            elif key in ("w", "k"):
                cursor_r = max(0, cursor_r - 1)
            elif key in ("s", "j"):
                cursor_r = min(editor_height - 1, cursor_r + 1)
            elif key in ("a", "h"):
                cursor_c = max(0, cursor_c - 1)
            elif key in ("d", "l"):
                cursor_c = min(editor_width - 1, cursor_c + 1)
            elif key in ("#", "$", ".", "@", " "):
                if key == " ":
                    grid[cursor_r][cursor_c] = " "
                else:
                    grid[cursor_r][cursor_c] = key

    def _save_editor_level(self, grid):
        """验证并保存编辑器中的关卡。

        Args:
            grid: 二维字符网格

        Returns:
            是否成功保存
        """
        # 统计元素
        player_count = 0
        box_count = 0
        target_count = 0

        for row in grid:
            for ch in row:
                if ch == "@":
                    player_count += 1
                elif ch == "$":
                    box_count += 1
                elif ch == ".":
                    target_count += 1
                elif ch == "*":
                    box_count += 1
                    target_count += 1
                elif ch == "+":
                    player_count += 1
                    target_count += 1

        if player_count != 1:
            return False
        if box_count < 1 or target_count < 1:
            return False
        if box_count != target_count:
            print(f"\n  {COLOR_YELLOW}提示：箱子数 ({box_count}) 与目标点数 ({target_count}) 不匹配。{COLOR_RESET}")
            confirm = input("  是否继续保存？(y/n): ").strip().lower()
            if confirm != "y":
                return False

        # 获取关卡名称
        print()
        name = input("  请输入关卡名称: ").strip()
        if not name:
            name = f"自定义关卡 {len(self.custom_levels) + 1}"

        # 裁剪空白行
        while grid and all(ch == " " for ch in grid[0]):
            grid.pop(0)
        while grid and all(ch == " " for ch in grid[-1]):
            grid.pop()

        # 裁剪空白列
        if grid:
            min_c = len(grid[0])
            max_c = 0
            for row in grid:
                for c, ch in enumerate(row):
                    if ch != " ":
                        min_c = min(min_c, c)
                        max_c = max(max_c, c)
            grid = [row[min_c : max_c + 1] for row in grid]

        board = ["".join(row) for row in grid]
        self.custom_levels.append((name, 2, board))
        self._save_custom_levels()
        return True


# ─── 主入口 ───────────────────────────────────────────────────────────────────


def main():
    """游戏主入口。"""
    game = Game()

    while True:
        choice = game.show_main_menu()

        if choice == 1:
            # 开始游戏（当前关卡）
            game.start_game()
        elif choice == 2:
            # 选择关卡
            idx = game.show_level_select()
            if idx is not None:
                game.start_game(idx)
        elif choice == 3:
            # 查看排行榜
            game.show_leaderboard()
        elif choice == 4:
            # 退出
            clear_screen()
            print(f"\n  {COLOR_GREEN}感谢游玩推箱子！再见！👋{COLOR_RESET}\n")
            sys.exit(0)


if __name__ == "__main__":
    main()
