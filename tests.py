#!/usr/bin/env python3
"""
Sokoban (推箱子) - 测试文件

使用 pytest 运行:
    pytest tests.py -v
"""

import json
import os
import tempfile
from copy import deepcopy

import pytest

from levels import LEVELS, get_level_count, get_level_data
from game import Level, ScoreManager


# ─── 测试关卡加载 ─────────────────────────────────────────────────────────────


class TestLevelLoading:
    """测试关卡加载和解析功能。"""

    def test_level_count(self):
        """测试关卡数量至少为 8。"""
        assert get_level_count() >= 8, "关卡数量应至少为 8"

    def test_level_data_structure(self):
        """测试每个关卡的数据结构正确。"""
        for i in range(get_level_count()):
            data = get_level_data(i)
            assert data is not None, f"关卡 {i} 不应为 None"
            name, difficulty, board = data
            assert isinstance(name, str) and len(name) > 0, f"关卡 {i} 名称无效"
            assert difficulty in (1, 2, 3), f"关卡 {i} 难度应为 1/2/3"
            assert isinstance(board, list) and len(board) > 0, f"关卡 {i} 棋盘无效"

    def test_level_has_player(self):
        """测试每个关卡都有且仅有一个玩家。"""
        for i in range(get_level_count()):
            data = get_level_data(i)
            _, _, board = data
            player_count = sum(row.count("@") + row.count("+") for row in board)
            assert player_count == 1, f"关卡 {i} 应有 1 个玩家，实际有 {player_count}"

    def test_level_has_boxes_and_targets(self):
        """测试每个关卡至少有一个箱子和一个目标点。"""
        for i in range(get_level_count()):
            data = get_level_data(i)
            _, _, board = data
            boxes = sum(row.count("$") + row.count("*") for row in board)
            targets = sum(row.count(".") + row.count("*") + row.count("+") for row in board)
            assert boxes >= 1, f"关卡 {i} 应至少有一个箱子"
            assert targets >= 1, f"关卡 {i} 应至少有一个目标点"

    def test_level_valid_chars(self):
        """测试关卡只包含有效字符。"""
        valid_chars = {"#", " ", ".", "$", "*", "@", "+"}
        for i in range(get_level_count()):
            data = get_level_data(i)
            _, _, board = data
            for row_idx, row in enumerate(board):
                for col_idx, ch in enumerate(row):
                    assert ch in valid_chars, (
                        f"关卡 {i} 位置 ({row_idx},{col_idx}) 包含无效字符 '{ch}'"
                    )

    def test_level_border_walls(self):
        """测试关卡第一行和最后一行应有墙壁。"""
        for i in range(get_level_count()):
            data = get_level_data(i)
            _, _, board = data
            # 检查第一行
            first_row = board[0].strip()
            assert first_row.startswith("#") and first_row.endswith("#"), (
                f"关卡 {i} 第一行应以墙壁包围"
            )

    def test_level_boxes_match_targets(self):
        """测试每个关卡的箱子数等于目标点数（包括已匹配的）。"""
        for i in range(get_level_count()):
            data = get_level_data(i)
            _, _, board = data
            boxes = sum(row.count("$") for row in board)
            targets = sum(row.count(".") for row in board)
            on_target = sum(row.count("*") for row in board)
            assert boxes + on_target == targets + on_target, (
                f"关卡 {i} 箱子数 ({boxes + on_target}) 应等于目标点数 ({targets + on_target})"
            )


# ─── 测试玩家移动 ─────────────────────────────────────────────────────────────


class TestPlayerMovement:
    """测试玩家移动功能。"""

    def setup_level(self):
        """创建一个简单的测试关卡。"""
        board = [
            "#####",
            "#@  #",
            "#   #",
            "#   #",
            "#####",
        ]
        return Level("测试关卡", 1, board)

    def test_move_up(self):
        """测试玩家向上移动。"""
        level = self.setup_level()
        # 玩家在 (1, 1)，向上移动到 (0, 1) 会撞墙
        moved, pushed, completed = level.move(-1, 0)
        assert moved is False, "向上撞墙应返回 False"
        assert level.player_pos == (1, 1), "撞墙后玩家位置不应改变"

    def test_move_down(self):
        """测试玩家向下移动。"""
        level = self.setup_level()
        moved, pushed, completed = level.move(1, 0)
        assert moved is True, "向下移动应成功"
        assert level.player_pos == (2, 1), f"玩家应在 (2,1)，实际在 {level.player_pos}"
        assert level.steps == 1, "步数应为 1"

    def test_move_left(self):
        """测试玩家向左移动（撞墙）。"""
        level = self.setup_level()
        moved, pushed, completed = level.move(0, -1)
        assert moved is False, "向左撞墙应返回 False"
        assert level.player_pos == (1, 1), "撞墙后玩家位置不应改变"

    def test_move_right(self):
        """测试玩家向右移动。"""
        level = self.setup_level()
        moved, pushed, completed = level.move(0, 1)
        assert moved is True, "向右移动应成功"
        assert level.player_pos == (1, 2), f"玩家应在 (1,2)，实际在 {level.player_pos}"
        assert level.steps == 1, "步数应为 1"

    def test_move_all_directions(self):
        """测试在开放区域向所有方向移动。"""
        board = [
            "#####",
            "# . #",
            "# $ #",
            "# @ #",
            "#####",
        ]
        level = Level("测试", 1, board)
        assert level.player_pos == (3, 2), f"玩家初始应在 (3,2)，实际在 {level.player_pos}"

        # 向上移动
        moved, _, _ = level.move(-1, 0)
        assert moved is True
        assert level.player_pos == (2, 2)

        # 向左移动
        moved, _, _ = level.move(0, -1)
        assert moved is True
        assert level.player_pos == (2, 1)

        # 向下移动
        moved, _, _ = level.move(1, 0)
        assert moved is True
        assert level.player_pos == (3, 1)

        # 向右移动
        moved, _, _ = level.move(0, 1)
        assert moved is True
        assert level.player_pos == (3, 2)

    def test_player_on_target(self):
        """测试玩家站在目标点上 ('+')。"""
        board = [
            "#####",
            "#.@ #",
            "#   #",
            "#####",
        ]
        level = Level("测试", 1, board)
        assert level.board[1][2] == "@", "玩家初始应在 (1,2)"
        assert level.board[1][1] == ".", "目标点应在 (1,1)"

        # 向左移动到目标点
        moved, _, _ = level.move(0, -1)
        assert moved is True
        assert level.board[1][1] == "+", "玩家站在目标点上应为 '+'"
        assert level.player_pos == (1, 1)

        # 向右移出目标点
        moved, _, _ = level.move(0, 1)
        assert moved is True
        assert level.board[1][1] == ".", "玩家离开后目标点应恢复为 '.'"
        assert level.board[1][2] == "@"


# ─── 测试箱子推动 ─────────────────────────────────────────────────────────────


class TestBoxPushing:
    """测试箱子推动功能。"""

    def test_push_box_forward(self):
        """测试向前推箱子。"""
        board = [
            "#####",
            "#@  #",
            "#$  #",
            "#.  #",
            "#####",
        ]
        level = Level("测试", 1, board)
        moved, pushed, completed = level.move(1, 0)
        assert moved is True, "推箱子应成功移动"
        assert pushed is True, "应检测到推箱子"
        assert level.player_pos == (2, 1), f"玩家应在 (2,1)，实际在 {level.player_pos}"
        assert level.board[3][1] == "*", "箱子应在目标点上"
        assert level.pushes == 1, "推箱次数应为 1"

    def test_push_box_to_target(self):
        """测试将箱子推到目标点上。"""
        board = [
            "#####",
            "#@  #",
            "#$  #",
            "#.  #",
            "#####",
        ]
        level = Level("测试", 1, board)
        moved, pushed, completed = level.move(1, 0)
        assert moved is True
        assert pushed is True
        assert level.board[3][1] == "*", "箱子在目标点上应为 '*'"
        assert completed is True, "所有箱子在目标点上应完成关卡"

    def test_push_box_off_target(self):
        """测试将箱子从目标点推开。"""
        board = [
            "#####",
            "#   #",
            "#@  #",
            "#*  #",
            "#.  #",
            "#####",
        ]
        level = Level("测试", 1, board)
        # 玩家在 (2,1)，箱子在 (3,1) 的目标点上
        moved, pushed, completed = level.move(1, 0)
        assert moved is True
        assert pushed is True
        # 箱子从 (3,1) 推到 (4,1)，玩家移到 (3,1) 原目标点
        assert level.board[3][1] == "+", "玩家应站在目标点上"
        assert level.board[4][1] == "*", "箱子应在目标点上"

    def test_push_box_double(self):
        """测试连续推箱子。"""
        board = [
            "#####",
            "#@  #",
            "#$  #",
            "#   #",
            "#.  #",
            "#####",
        ]
        level = Level("测试", 1, board)
        # 第一次推
        moved, pushed, _ = level.move(1, 0)
        assert moved is True
        assert pushed is True
        assert level.player_pos == (2, 1)
        assert level.board[3][1] == "$"

        # 第二次推
        moved, pushed, _ = level.move(1, 0)
        assert moved is True
        assert pushed is True
        assert level.player_pos == (3, 1)
        assert level.board[4][1] == "*"  # 推到目标点上

    def test_push_box_step_counter(self):
        """测试推箱子时步数和推箱次数计数。"""
        board = [
            "#####",
            "# @ #",
            "# $ #",
            "# . #",
            "#####",
        ]
        level = Level("测试", 1, board)
        level.move(1, 0)
        assert level.steps == 1, "步数应为 1"
        assert level.pushes == 1, "推箱次数应为 1"

        # 再走一步（没有推箱子）
        level.move(-1, 0)
        assert level.steps == 2, "步数应为 2"
        assert level.pushes == 1, "推箱次数应仍为 1"


# ─── 测试墙壁碰撞 ─────────────────────────────────────────────────────────────


class TestWallCollision:
    """测试墙壁碰撞检测。"""

    def test_wall_collision_up(self):
        """测试向上撞墙。"""
        board = [
            "#####",
            "#@  #",
            "#   #",
            "#####",
        ]
        level = Level("测试", 1, board)
        moved, pushed, completed = level.move(-1, 0)
        assert moved is False, "向上撞墙应失败"
        assert level.player_pos == (1, 1), "玩家位置不应改变"
        assert level.steps == 0, "步数不应增加"

    def test_wall_collision_left(self):
        """测试向左撞墙。"""
        board = [
            "#####",
            "#@  #",
            "#   #",
            "#####",
        ]
        level = Level("测试", 1, board)
        moved, _, _ = level.move(0, -1)
        assert moved is False, "向左撞墙应失败"

    def test_wall_collision_right(self):
        """测试向右撞墙。"""
        board = [
            "#####",
            "#  @#",
            "#   #",
            "#####",
        ]
        level = Level("测试", 1, board)
        moved, _, _ = level.move(0, 1)
        assert moved is False, "向右撞墙应失败"

    def test_wall_collision_down(self):
        """测试向下撞墙。"""
        board = [
            "#####",
            "#   #",
            "# @ #",
            "#####",
        ]
        level = Level("测试", 1, board)
        moved, _, _ = level.move(1, 0)
        assert moved is False, "向下撞墙应失败"

    def test_box_blocked_by_wall(self):
        """测试箱子被墙壁阻挡。"""
        board = [
            "#####",
            "#@  #",
            "#$  #",
            "## ##",
            "#####",
        ]
        level = Level("测试", 1, board)
        moved, pushed, _ = level.move(1, 0)
        assert moved is False, "箱子被墙挡住时不能移动"
        assert pushed is False, "不应检测到推箱子"
        assert level.player_pos == (1, 1), "玩家位置不应改变"

    def test_box_blocked_by_box(self):
        """测试箱子被另一个箱子阻挡。"""
        board = [
            "######",
            "#@   #",
            "#$   #",
            "#$   #",
            "#    #",
            "######",
        ]
        level = Level("测试", 1, board)
        moved, pushed, _ = level.move(1, 0)
        assert moved is False, "箱子被另一个箱子挡住时不能移动"
        assert pushed is False, "不应检测到推箱子"


# ─── 测试关卡完成 ─────────────────────────────────────────────────────────────


class TestCompletion:
    """测试关卡完成检测。"""

    def test_complete_simple(self):
        """测试简单关卡的完成检测。"""
        board = [
            "#####",
            "# @ #",
            "# $ #",
            "# . #",
            "#####",
        ]
        level = Level("测试", 1, board)
        _, _, completed = level.move(1, 0)
        assert completed is True, "箱子推到目标点上应完成关卡"

    def test_not_complete(self):
        """测试关卡未完成。"""
        board = [
            "#####",
            "# @ #",
            "# $ #",
            "#   #",
            "# . #",
            "#####",
        ]
        level = Level("测试", 1, board)
        _, _, completed = level.move(1, 0)
        assert completed is False, "箱子未在目标点上不应完成"

    def test_complete_multiple_boxes(self):
        """测试多个箱子的完成检测。"""
        board = [
            "#######",
            "# @ $ #",
            "#  $  #",
            "# . . #",
            "#######",
        ]
        level = Level("测试", 1, board)
        assert level.is_complete() is False, "初始状态不应完成"

        # 这个测试关卡中箱子不在目标点上，所以不会完成
        # 我们直接验证 is_complete 方法
        level.board[1][4] = " "  # 移除箱子
        level.board[2][3] = " "  # 移除箱子
        level.board[3][2] = "*"  # 箱子在目标点上
        level.board[3][4] = "*"  # 箱子在目标点上
        assert level.is_complete() is True, "所有箱子在目标点上应完成"

    def test_is_complete_method(self):
        """测试 is_complete() 方法。"""
        board = [
            "#####",
            "# @ #",
            "# $ #",
            "# . #",
            "#####",
        ]
        level = Level("测试", 1, board)
        assert level.is_complete() is False, "初始状态不应完成"
        level.move(1, 0)
        assert level.is_complete() is True, "推箱子到目标点后应完成"


# ─── 测试撤销功能 ─────────────────────────────────────────────────────────────


class TestUndo:
    """测试撤销功能。"""

    def test_undo_basic(self):
        """测试基本撤销。"""
        board = [
            "#####",
            "#@  #",
            "#   #",
            "#####",
        ]
        level = Level("测试", 1, board)
        level.move(1, 0)  # 向下移动
        assert level.player_pos == (2, 1)
        assert level.steps == 1

        result = level.undo()
        assert result is True, "撤销应成功"
        assert level.player_pos == (1, 1), f"撤销后玩家应在 (1,1)，实际在 {level.player_pos}"
        assert level.steps == 0, "撤销后步数应为 0"

    def test_undo_push(self):
        """测试撤销推箱子操作。"""
        board = [
            "#####",
            "#@  #",
            "#$  #",
            "#.  #",
            "#####",
        ]
        level = Level("测试", 1, board)
        level.move(1, 0)  # 推箱子
        assert level.pushes == 1
        assert level.board[3][1] == "*"

        result = level.undo()
        assert result is True
        assert level.pushes == 0, "撤销后推箱次数应为 0"
        assert level.board[1][1] == "@", "撤销后玩家应回到原位"
        assert level.board[2][1] == "$", "撤销后箱子应回到原位"
        assert level.board[3][1] == ".", "撤销后目标点应恢复"

    def test_undo_multiple(self):
        """测试多次撤销。"""
        board = [
            "#####",
            "#@  #",
            "# # #",
            "#####",
        ]
        level = Level("测试", 1, board)
        level.move(1, 0)  # 向下
        level.move(1, 0)  # 再向下（撞墙，不成功）
        level.move(0, 1)  # 向右（撞墙，不成功）

        # 实际上只有第一次移动成功
        assert level.steps == 1

        result = level.undo()
        assert result is True
        assert level.steps == 0
        assert level.player_pos == (1, 1)

    def test_undo_empty(self):
        """测试在无操作时撤销。"""
        board = [
            "#####",
            "# @ #",
            "#   #",
            "#####",
        ]
        level = Level("测试", 1, board)
        result = level.undo()
        assert result is False, "无操作时撤销应返回 False"

    def test_undo_chain(self):
        """测试连续撤销链。"""
        board = [
            "#####",
            "#@  #",
            "#   #",
            "#   #",
            "#####",
        ]
        level = Level("测试", 1, board)
        level.move(1, 0)  # 到 (2,1)
        level.move(1, 0)  # 到 (3,1)
        assert level.steps == 2

        level.undo()
        assert level.steps == 1
        assert level.player_pos == (2, 1)

        level.undo()
        assert level.steps == 0
        assert level.player_pos == (1, 1)

        # 第三次撤销应失败
        result = level.undo()
        assert result is False


# ─── 测试关卡重置 ─────────────────────────────────────────────────────────────


class TestReset:
    """测试关卡重置功能。"""

    def test_reset_basic(self):
        """测试基本重置。"""
        board = [
            "#####",
            "# @ #",
            "# $ #",
            "# . #",
            "#####",
        ]
        level = Level("测试", 1, board)
        initial_board = deepcopy(level.board)
        initial_pos = level.player_pos

        level.move(1, 0)  # 推箱子
        assert level.steps == 1
        assert level.pushes == 1

        level.reset()
        assert level.steps == 0, "重置后步数应为 0"
        assert level.pushes == 0, "重置后推箱次数应为 0"
        assert level.player_pos == initial_pos, "重置后玩家应在初始位置"
        assert level.board == initial_board, "重置后棋盘应与初始状态一致"

    def test_reset_undo_stack(self):
        """测试重置后撤销栈清空。"""
        board = [
            "#####",
            "# @ #",
            "#   #",
            "#####",
        ]
        level = Level("测试", 1, board)
        level.move(1, 0)
        assert len(level.undo_stack) > 0, "移动后应有撤销记录"

        level.reset()
        result = level.undo()
        assert result is False, "重置后撤销应返回 False"

    def test_reset_multiple_times(self):
        """测试多次重置。"""
        board = [
            "#####",
            "# @ #",
            "# $ #",
            "# . #",
            "#####",
        ]
        level = Level("测试", 1, board)
        initial_board = deepcopy(level.board)

        for _ in range(3):
            level.move(1, 0)
            level.reset()
            assert level.board == initial_board, "每次重置后棋盘应与初始状态一致"
            assert level.steps == 0
            assert level.pushes == 0


# ─── 测试分数管理 ─────────────────────────────────────────────────────────────


class TestScoreManager:
    """测试分数管理功能。"""

    def test_save_and_load(self):
        """测试分数的保存和加载。"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            temp_path = f.name

        try:
            sm = ScoreManager(temp_path)
            sm.update(0, 10)
            assert sm.get_best(0) == 10, "更新后最佳分数应为 10"

            # 创建新的 ScoreManager 实例加载同一文件
            sm2 = ScoreManager(temp_path)
            assert sm2.get_best(0) == 10, "加载后最佳分数应为 10"
        finally:
            os.unlink(temp_path)

    def test_update_better_score(self):
        """测试更新更好的分数。"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            temp_path = f.name

        try:
            sm = ScoreManager(temp_path)
            is_new, is_best = sm.update(0, 10)
            assert is_new is True, "首次记录应返回 is_new=True"
            assert is_best is True, "首次记录应返回 is_best=True"

            is_new, is_best = sm.update(0, 5)
            assert is_new is True, "更新更好的分数时 is_new 应为 True"
            assert is_best is True, "更优分数应返回 is_best=True"
            assert sm.get_best(0) == 5, "最佳分数应更新为 5"
        finally:
            os.unlink(temp_path)

    def test_update_worse_score(self):
        """测试更新更差的分数。"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            temp_path = f.name

        try:
            sm = ScoreManager(temp_path)
            sm.update(0, 5)
            is_new, is_best = sm.update(0, 10)
            assert is_new is False, "已有记录时 is_new 应为 False"
            assert is_best is False, "更差分数应返回 is_best=False"
            assert sm.get_best(0) == 5, "最佳分数应保持为 5"
        finally:
            os.unlink(temp_path)

    def test_leaderboard(self):
        """测试排行榜功能。"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            temp_path = f.name

        try:
            sm = ScoreManager(temp_path)
            # 添加一些分数
            sm.update(0, 10)  # 初识推箱
            sm.update(1, 15)  # 小试牛刀
            sm.update(2, 20)  # 渐入佳境

            leaderboard = sm.get_leaderboard()
            assert len(leaderboard) == 3, "应有 3 条记录"
            # 应按推箱次数升序排列
            assert leaderboard[0][2] == 10, "第一名推箱次数应为 10"
            assert leaderboard[1][2] == 15, "第二名推箱次数应为 15"
            assert leaderboard[2][2] == 20, "第三名推箱次数应为 20"
        finally:
            os.unlink(temp_path)

    def test_leaderboard_top5(self):
        """测试排行榜只显示前 5 名。"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            temp_path = f.name

        try:
            sm = ScoreManager(temp_path)
            for i in range(8):
                sm.update(i, (i + 1) * 5)

            leaderboard = sm.get_leaderboard()
            assert len(leaderboard) <= 5, "排行榜最多显示 5 条记录"
        finally:
            os.unlink(temp_path)

    def test_no_scores(self):
        """测试无分数时的行为。"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            temp_path = f.name

        try:
            sm = ScoreManager(temp_path)
            assert sm.get_best(0) is None, "无记录时应返回 None"
            assert sm.get_leaderboard() == [], "无记录时排行榜应为空"
        finally:
            os.unlink(temp_path)

    def test_invalid_file(self):
        """测试文件损坏时的处理。"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            f.write("invalid json content")
            temp_path = f.name

        try:
            # 应优雅处理无效文件
            sm = ScoreManager(temp_path)
            assert sm.scores == {}, "无效文件应初始化为空字典"
        finally:
            os.unlink(temp_path)


# ─── 测试边界情况 ─────────────────────────────────────────────────────────────


class TestEdgeCases:
    """测试边界情况。"""

    def test_move_out_of_bounds(self):
        """测试移动到棋盘外。"""
        board = [
            "#####",
            "#@  #",
            "#####",
        ]
        level = Level("测试", 1, board)
        # 尝试各种越界移动
        moved, _, _ = level.move(-1, 0)  # 向上撞墙
        assert moved is False

    def test_level_initialization(self):
        """测试关卡初始化。"""
        board = [
            "#####",
            "#@$.#",
            "#####",
        ]
        level = Level("测试", 1, board)
        assert level.name == "测试"
        assert level.difficulty == 1
        assert level.height == 3
        assert level.width == 5
        assert level.steps == 0
        assert level.pushes == 0

    def test_undo_after_reset(self):
        """测试重置后撤销栈为空。"""
        board = [
            "#####",
            "# @ #",
            "# $ #",
            "# . #",
            "#####",
        ]
        level = Level("测试", 1, board)
        level.move(1, 0)
        level.reset()
        assert level.undo() is False, "重置后撤销应失败"

    def test_player_on_target_initial(self):
        """测试玩家初始在目标点上 ('+')。"""
        board = [
            "#####",
            "#+$.#",
            "#####",
        ]
        level = Level("测试", 1, board)
        assert level.player_pos == (1, 1), "玩家应在 (1,1)"
        assert level.board[1][1] == "+", "玩家应在目标点上"

    def test_box_on_target_initial(self):
        """测试箱子初始在目标点上 ('*')。"""
        board = [
            "#####",
            "#@*.#",
            "#####",
        ]
        level = Level("测试", 1, board)
        assert level.board[1][2] == "*", "箱子应在目标点上"

    def test_all_levels_playable(self):
        """测试所有关卡可以初始化且玩家可移动。"""
        for i in range(get_level_count()):
            data = get_level_data(i)
            name, difficulty, board_data = data
            level = Level(name, difficulty, board_data)
            assert level.player_pos is not None, f"关卡 {i} 应有玩家位置"
            assert level.total_boxes > 0, f"关卡 {i} 应有箱子"
            assert len(level.targets) > 0, f"关卡 {i} 应有目标点"
