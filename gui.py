import os
import tkinter as tk
from tkinter import messagebox
from typing import Optional, Dict, List
from board import Board

CELL_SIZE = 60


def dim_color(hex_color: str) -> str:

    try:
        hex_color = hex_color.lstrip("#")
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        nr = (r + 255) // 2
        ng = (g + 255) // 2
        nb = (b + 255) // 2
        return f"#{nr:02x}{ng:02x}{nb:02x}"
    except Exception:
        return "#cccccc"


class UnblockJamGUI:

    def __init__(self, root: tk.Tk, board: Board):
        self.root = root
        self.board = board
        self.initial_board = board.clone()

        self.selected_piece_id: Optional[str] = None
        self.dragging_piece_id: Optional[str] = None
        self.drag_start_x = 0
        self.drag_start_y = 0

        self.history: List[Board] = []
        self.piece_items: Dict[str, List[int]] = {}

        self.root.title("Color Exit Puzzle")

        canvas_width = board.width * CELL_SIZE
        canvas_height = board.height * CELL_SIZE

        self.canvas = tk.Canvas(
            root,
            width=canvas_width,
            height=canvas_height,
            bg="white",
            highlightthickness=0,
        )
        self.canvas.grid(row=0, column=0, rowspan=3, padx=10, pady=10)

        self.canvas.bind("<Button-1>", self.on_canvas_press)
        self.canvas.bind("<ButtonRelease-1>", self.on_canvas_release)

        self.info_label = tk.Label(root, text="Select and drag a piece.")
        self.info_label.grid(row=0, column=1, padx=10, pady=5)

        self.btn_undo = tk.Button(root, text="Undo", width=10, command=self.undo)
        self.btn_undo.grid(row=1, column=1, pady=5)

        self.btn_reset = tk.Button(root, text="Reset", width=10, command=self.reset)
        self.btn_reset.grid(row=2, column=1, pady=5)

        self.draw_board()

    def draw_board(self):

        self.canvas.delete("all")
        self.piece_items.clear()

        for r in range(self.board.height + 1):
            y = r * CELL_SIZE
            self.canvas.create_line(
                0, y, self.board.width * CELL_SIZE, y, fill="#e0e0e0"
            )


        for c in range(self.board.width + 1):
            x = c * CELL_SIZE
            self.canvas.create_line(
                x, 0, x, self.board.height * CELL_SIZE, fill="#e0e0e0"
            )

        for color_id, cells in self.board.gates.items():
            color = self.board.gate_colors.get(color_id, "#00aa00")

            for r, c in cells:
                if r == 0:
                    self.canvas.create_line(
                        c * CELL_SIZE,
                        0,
                        (c + 1) * CELL_SIZE,
                        0,
                        fill=color,
                        width=8,
                    )

                elif r == self.board.height - 1:
                    self.canvas.create_line(
                        c * CELL_SIZE,
                        self.board.height * CELL_SIZE,
                        (c + 1) * CELL_SIZE,
                        self.board.height * CELL_SIZE,
                        fill=color,
                        width=8,
                    )
                elif c == 0:
                    self.canvas.create_line(
                        0,
                        r * CELL_SIZE,
                        0,
                        (r + 1) * CELL_SIZE,
                        fill=color,
                        width=8,
                    )
                elif c == self.board.width - 1:

                    self.canvas.create_line(
                        self.board.width * CELL_SIZE,
                        r * CELL_SIZE,
                        self.board.width * CELL_SIZE,
                        (r + 1) * CELL_SIZE,
                        fill=color,
                        width=8,
                    )

        for r, c in self.board.obstacles:

            x1 = c * CELL_SIZE + 5
            y1 = r * CELL_SIZE + 5
            x2 = (c + 1) * CELL_SIZE - 5
            y2 = (r + 1) * CELL_SIZE - 5
            self.canvas.create_rectangle(
                x1, y1, x2, y2, fill="black", outline="black", width=1
            )


        for pid, piece in self.board.pieces.items():
            cells = piece.cells()
            cell_set = set(cells)
            item_ids: List[int] = []

            for r, c in cells:
                x1 = c * CELL_SIZE + 8
                y1 = r * CELL_SIZE + 8
                x2 = (c + 1) * CELL_SIZE - 8
                y2 = (r + 1) * CELL_SIZE - 8

                fill_color = piece.color if piece.frozen_for == 0 else dim_color(
                    piece.color
                )

                rect_id = self.canvas.create_rectangle(
                    x1, y1, x2, y2, fill=fill_color, outline=fill_color, width=1
                )

                item_ids.append(rect_id)



            border_color = "#444444"
            border_width = 3


            for r, c in cells:
                x1 = c * CELL_SIZE + 8
                y1 = r * CELL_SIZE + 8
                x2 = (c + 1) * CELL_SIZE - 8
                y2 = (r + 1) * CELL_SIZE - 8

                if (r - 1, c) not in cell_set:
                    self.canvas.create_line(
                        x1, y1, x2, y1, fill=border_color, width=border_width
                    )
                if (r + 1, c) not in cell_set:
                    self.canvas.create_line(
                        x1, y2, x2, y2, fill=border_color, width=border_width
                    )
                if (r, c - 1) not in cell_set:
                    self.canvas.create_line(
                        x1, y1, x1, y2, fill=border_color, width=border_width
                    )
                if (r, c + 1) not in cell_set:
                    self.canvas.create_line(
                        x2, y1, x2, y2, fill=border_color, width=border_width
                    )

            self.piece_items[pid] = item_ids

            rows = [r for (r, _) in cells]
            cols = [c for (_, c) in cells]
            r_min, r_max = min(rows), max(rows)
            c_min, c_max = min(cols), max(cols)

            x1_piece = c_min * CELL_SIZE + 8
            y1_piece = r_min * CELL_SIZE + 8
            x2_piece = (c_max + 1) * CELL_SIZE - 8
            y2_piece = (r_max + 1) * CELL_SIZE - 8

            cx = (x1_piece + x2_piece) / 2
            cy = (y1_piece + y2_piece) / 2

            axis_icon = ""
            if piece.move_mode == "horizontal":
                axis_icon = "↔"
            elif piece.move_mode == "vertical":
                axis_icon = "↕"

            if axis_icon:
                self.canvas.create_text(
                    cx, cy, text=axis_icon, fill="black", font=("Arial", 16, "bold")
                )

            if piece.frozen_for > 0:
                self.canvas.create_text(
                    x1_piece + 6,
                    y1_piece + 6,
                    text="❄",
                    fill="black",
                    font=("Arial", 10, "bold"),
                )

            moves = {
                "up": self.board.can_move(pid, "up"),
                "down": self.board.can_move(pid, "down"),
                "left": self.board.can_move(pid, "left"),
                "right": self.board.can_move(pid, "right"),
            }

            arrow_color = "black"

            if moves["up"]:
                self.canvas.create_text(
                    cx,
                    y1_piece + 10,
                    text="↑",
                    fill=arrow_color,
                    font=("Arial", 11, "bold"),
                )
            if moves["down"]:
                self.canvas.create_text(
                    cx,
                    y2_piece - 10,
                    text="↓",
                    fill=arrow_color,
                    font=("Arial", 11, "bold"),
                )
            if moves["left"]:
                self.canvas.create_text(
                    x1_piece + 10,
                    cy,
                    text="←",
                    fill=arrow_color,
                    font=("Arial", 11, "bold"),
                )
            if moves["right"]:
                self.canvas.create_text(
                    x2_piece - 10,
                    cy,
                    text="→",
                    fill=arrow_color,
                    font=("Arial", 11, "bold"),
                )

        self.update_info_label()

    def on_canvas_press(self, event):
        col = event.x // CELL_SIZE
        row = event.y // CELL_SIZE

        if (
            row < 0
            or row >= self.board.height
            or col < 0
            or col >= self.board.width
        ):
            self.selected_piece_id = None
            self.dragging_piece_id = None
            self.highlight_selection()
            self.update_info_label()
            return

        pid = self.board.piece_at(row, col)
        self.selected_piece_id = pid
        self.dragging_piece_id = pid
        self.drag_start_x = event.x
        self.drag_start_y = event.y

        self.highlight_selection()
        self.update_info_label()

    def on_canvas_release(self, event):
        if not self.dragging_piece_id:
            return

        dx = event.x - self.drag_start_x
        dy = event.y - self.drag_start_y
        threshold = CELL_SIZE // 4

        if abs(dx) < threshold and abs(dy) < threshold:
            self.dragging_piece_id = None
            return

        if abs(dx) > abs(dy):
            direction = "right" if dx > 0 else "left"
        else:
            direction = "down" if dy > 0 else "up"

        pid = self.dragging_piece_id
        self.dragging_piece_id = None
        self.selected_piece_id = pid

        self.move_selected(direction)


    def highlight_selection(self):
        for pid, items in self.piece_items.items():
            for item_id in items:
                fill = self.canvas.itemcget(item_id, "fill")
                self.canvas.itemconfig(item_id, width=1, outline=fill)

        if self.selected_piece_id in self.piece_items:
            for item_id in self.piece_items[self.selected_piece_id]:
                self.canvas.itemconfig(item_id, width=4, outline="#ffcc00")

    def update_info_label(self):
        if self.selected_piece_id:
            self.info_label.config(text=f"Selected: {self.selected_piece_id}")
        else:
            self.info_label.config(text="Select and drag a piece.")


    def move_selected(self, direction: str):
        pid = self.selected_piece_id
        if pid is None:
            return

        if not self.board.can_move(pid, direction):
            return

        self.history.append(self.board.clone())
        self.board = self.board.move(pid, direction)
        piece = self.board.pieces.get(pid)

        if piece and getattr(piece, "ready_to_exit", False):
            self.fade_out_piece(pid)
            return

        self.draw_board()
        self.highlight_selection()

    def fade_out_piece(self, pid: str, alpha: float = 1.0, steps: int = 10):
        if pid not in self.piece_items:
            return

        items = self.piece_items[pid]
        piece = self.board.pieces[pid]

        if alpha <= 0:
            if pid in self.board.pieces:
                del self.board.pieces[pid]
            if hasattr(self.board, "on_piece_exited"):
                self.board.on_piece_exited()
            self.draw_board()
            if self.board.is_goal():
                messagebox.showinfo("Unblock jam puzzle", "you won")
            return

        base = piece.color.lstrip("#")
        r = int(base[0:2], 16)
        g = int(base[2:4], 16)
        b = int(base[4:6], 16)

        blend = 1.0 - alpha
        nr = int(r * alpha + 243 * blend)
        ng = int(g * alpha + 230 * blend)
        nb = int(b * alpha + 214 * blend)
        fade_color = f"#{nr:02x}{ng:02x}{nb:02x}"

        for item_id in items:
            self.canvas.itemconfig(item_id, fill=fade_color, outline=fade_color)

        self.root.after(
            30, lambda: self.fade_out_piece(pid, alpha - (1 / steps), steps)
        )

    def undo(self):
        if not self.history:
            return
        self.board = self.history.pop()
        self.selected_piece_id = None
        self.draw_board()

    def reset(self):
        self.board = self.initial_board.clone()
        self.history.clear()
        self.selected_piece_id = None
        self.draw_board()


def choose_level_and_run(root: tk.Tk):
    base = os.path.dirname(os.path.abspath(__file__))
    levels_dir = os.path.join(base, "levels")

    if not os.path.exists(levels_dir):
        os.makedirs(levels_dir)
        messagebox.showinfo(
            "Levels folder created",
            "A 'levels' folder was missing. I created one.\n"
            "Add at least one JSON level inside it.",
        )
        return

    files = [f for f in os.listdir(levels_dir) if f.endswith(".json")]
    files.sort()
    if not files:
        messagebox.showerror("Error", "No JSON levels found in the levels folder.")
        return

    chosen = os.environ.get("UNBLOCK_JAM_LEVEL", "").strip()
    if chosen and chosen in files:
        filename = chosen
    else:
        filename = files[0]  # fallback

    level_path = os.path.join(levels_dir, filename)
    board = Board.from_json(level_path)
    UnblockJamGUI(root, board)

def run_gui():
    root = tk.Tk()
    choose_level_and_run(root)
    root.mainloop()
