# board.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple, List, Set, Optional
import json

Coordinate = Tuple[int, int]


@dataclass(slots=True)
class Piece:
    id: str
    coords: List[Coordinate]
    movable: bool
    move_mode: str          
    color_id: int
    color: str
    frozen_for: int = 0
    ready_to_exit: bool = False

    def cells(self) -> List[Coordinate]:
        # kept for compatibility with your code
        return self.coords


class Board:
    __slots__ = (
        "width",
        "height",
        "pieces",
        "obstacles",
        "gates",
        "gate_colors",
        "gate_cell_color",
        "_occ_cache",
        "_ckey",
    )

    def __init__(
        self,
        width: int,
        height: int,
        pieces: Dict[str, Piece],
        obstacles: Set[Coordinate],
        gates: Dict[int, Set[Coordinate]],
        gate_colors: Dict[int, str],
        gate_cell_color: Dict[Coordinate, int],
    ):
        self.width = width
        self.height = height
        self.pieces = pieces

        # STATIC across clones (safe to share)
        self.obstacles = obstacles
        self.gates = gates
        self.gate_colors = gate_colors
        self.gate_cell_color = gate_cell_color

        # Caches (per-board)
        self._occ_cache: Optional[Dict[Coordinate, str]] = None
        self._ckey: Optional[tuple] = None

    

    @classmethod
    def from_json(cls, path: str) -> "Board":
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        height = int(data["rows"])
        width = int(data["cols"])

        palette = {
            1: "#ff6b6b",
            2: "#4d96ff",
            3: "#6eda78",
            4: "#ff80ed",
            5: "#ffd93d",
            6: "#a55eea",
            7: "#00d2d3",
        }

        pieces: Dict[str, Piece] = {}

        for index, shape in enumerate(data.get("shapes", []), start=1):
            color_id = int(shape["colors"])
            coords = [(int(rc[0]), int(rc[1])) for rc in shape["coordinates"]]

            direction = shape.get("direction")
            if direction is None:
                move_mode = "free"
            else:
                d = str(direction).lower()
                if d in ("horizontal", "h"):
                    move_mode = "horizontal"
                elif d in ("vertical", "v"):
                    move_mode = "vertical"
                else:
                    move_mode = "free"

            frozen = shape.get("frozen_for", None)
            if frozen is None:
                frozen = shape.get("unlock_after", 0)
            frozen = int(frozen)

            pid = f"P{index}"
            pieces[pid] = Piece(
                id=pid,
                coords=coords,
                movable=True,
                move_mode=move_mode,
                color_id=color_id,
                color=palette.get(color_id, "#cccccc"),
                frozen_for=frozen,
                ready_to_exit=False,
            )

        obstacles: Set[Coordinate] = set()
        for rc in data.get("blocks", []):
            obstacles.add((int(rc[0]), int(rc[1])))

        gates: Dict[int, Set[Coordinate]] = {}
        gate_colors: Dict[int, str] = {}
        gate_cell_color: Dict[Coordinate, int] = {}

        for g in data.get("exists", []):
            color_id = int(g["color"])
            cells = {(int(rc[0]), int(rc[1])) for rc in g["coordinates"]}

            gates.setdefault(color_id, set()).update(cells)
            gate_colors[color_id] = palette.get(color_id, "#00aa00")

            for coord in cells:
                gate_cell_color[coord] = color_id

        return cls(
            width=width,
            height=height,
            pieces=pieces,
            obstacles=obstacles,
            gates=gates,
            gate_colors=gate_colors,
            gate_cell_color=gate_cell_color,
        )

   
    def _invalidate_caches(self) -> None:
        self._occ_cache = None
        self._ckey = None

    def clone(self) -> "Board":
        # FAST: copy only pieces; share static structures
        new_pieces: Dict[str, Piece] = {}
        for pid, p in self.pieces.items():
            new_pieces[pid] = Piece(
                id=p.id,
                coords=p.coords.copy(),  # list copy
                movable=p.movable,
                move_mode=p.move_mode,
                color_id=p.color_id,
                color=p.color,
                frozen_for=p.frozen_for,
                ready_to_exit=p.ready_to_exit,
            )

        nb = Board(
            width=self.width,
            height=self.height,
            pieces=new_pieces,
            obstacles=self.obstacles,
            gates=self.gates,
            gate_colors=self.gate_colors,
            gate_cell_color=self.gate_cell_color,
        )
        return nb

    
    def state_key(self) -> tuple:
        items = []
        for pid in sorted(self.pieces.keys()):
            p = self.pieces[pid]
            cells = tuple(sorted(p.coords))
            items.append((pid, p.color_id, p.move_mode, p.frozen_for, cells))
        return tuple(items)

    

    def _occupied_cells(self) -> Dict[Coordinate, str]:
        if self._occ_cache is not None:
            return self._occ_cache

        occ: Dict[Coordinate, str] = {cell: "#" for cell in self.obstacles}
        for pid, piece in self.pieces.items():
            for cell in piece.coords:
                occ[cell] = pid

        self._occ_cache = occ
        return occ

    def piece_at(self, row: int, col: int) -> Optional[str]:
        value = self._occupied_cells().get((row, col))
        if value is None or value == "#":
            return None
        return value

   

    def can_move(self, piece_id: str, direction: str) -> bool:
        piece = self.pieces.get(piece_id)
        if piece is None or (not piece.movable) or piece.frozen_for > 0:
            return False

        d = direction.lower()
        if d in ("left", "l"):
            dr, dc = 0, -1
        elif d in ("right", "r"):
            dr, dc = 0, 1
        elif d in ("up", "u"):
            dr, dc = -1, 0
        elif d in ("down", "d"):
            dr, dc = 1, 0
        else:
            return False

        if piece.move_mode == "horizontal" and dr != 0:
            return False
        if piece.move_mode == "vertical" and dc != 0:
            return False

        occupied = self._occupied_cells().copy()
        for cell in piece.coords:
            occupied.pop(cell, None)

        for (r, c) in piece.coords:
            nr, nc = r + dr, c + dc

            if nr < 0 or nr >= self.height or nc < 0 or nc >= self.width:
                return False

            if (nr, nc) in occupied:
                return False

            gate_color = self.gate_cell_color.get((nr, nc))
            if gate_color is not None and gate_color != piece.color_id:
                return False

        return True

    def _on_its_gate(self, piece: Piece) -> bool:
        for cell in piece.coords:
            if self.gate_cell_color.get(cell) == piece.color_id:
                return True
        return False

    def move(self, piece_id: str, direction: str) -> "Board":
        if not self.can_move(piece_id, direction):
            raise ValueError(f"Cannot move piece {piece_id} to {direction}")
        return self.move_unchecked(piece_id, direction)

    def move_unchecked(self, piece_id: str, direction: str) -> "Board":
        nb = self.clone()
        piece = nb.pieces.get(piece_id)
        if piece is None:
            return nb

        d = direction.lower()
        if d in ("left", "l"):
            dr, dc = 0, -1
        elif d in ("right", "r"):
            dr, dc = 0, 1
        elif d in ("up", "u"):
            dr, dc = -1, 0
        elif d in ("down", "d"):
            dr, dc = 1, 0
        else:
            return nb

        piece.coords = [(r + dr, c + dc) for (r, c) in piece.coords]
        piece.ready_to_exit = nb._on_its_gate(piece)

        nb._invalidate_caches()
        return nb

    def on_piece_exited(self) -> None:
        for p in self.pieces.values():
            if p.frozen_for > 0:
                p.frozen_for -= 1
        self._invalidate_caches()

    def is_goal(self) -> bool:
        return len(self.pieces) == 0

    def __str__(self) -> str:
        grid = [["." for _ in range(self.width)] for _ in range(self.height)]
        for r, c in self.obstacles:
            if 0 <= r < self.height and 0 <= c < self.width:
                grid[r][c] = "#"
        for pid, piece in self.pieces.items():
            for r, c in piece.coords:
                if 0 <= r < self.height and 0 <= c < self.width:
                    grid[r][c] = pid
        return "\n".join(" ".join(row) for row in grid)
