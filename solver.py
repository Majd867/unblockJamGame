# solver.py
import os
import sys
import time
import heapq
import random
import tracemalloc
from collections import deque
from typing import List, Tuple, Optional, Dict, Set
from board import Board

Move = Tuple[str, str]

DIRS = {
    "left": (0, -1),
    "right": (0, 1),
    "up": (-1, 0),
    "down": (1, 0),
}

DIR_PRIORITY = {"up": 0, "left": 1, "right": 2, "down": 3}
OPPOSITE_DIR = {"up": "down", "down": "up", "left": "right", "right": "left"}



def canonical_key(board: Board):
    items = []
    for p in board.pieces.values():
        cells = tuple(sorted(p.coords))
        items.append((p.color_id, p.move_mode, p.frozen_for, cells))
    items.sort()
    return tuple(items)


def state_key(board: Board) -> tuple:
    k = getattr(board, "_ckey", None)
    if k is None:
        k = canonical_key(board)
        setattr(board, "_ckey", k)
    return k



def levels_dir_path():
    base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, "levels")


def list_levels():
    levels_dir = levels_dir_path()
    files = sorted([f for f in os.listdir(levels_dir) if f.endswith(".json")])
    if not files:
        raise FileNotFoundError("No JSON levels in 'levels' folder.")
    return files


def load_level_by_name(filename: str) -> Board:
    levels_dir = levels_dir_path()
    level_path = os.path.join(levels_dir, filename)
    if not os.path.exists(level_path):
        raise FileNotFoundError(f"Level file not found: {level_path}")
    print(f"Loading level file: {filename}")
    return Board.from_json(level_path)


def load_selected_level() -> Board:
    files = list_levels()
    chosen = os.environ.get("UNBLOCK_JAM_LEVEL", "").strip()
    if chosen and chosen in files:
        return load_level_by_name(chosen)
    return load_level_by_name(files[0])



def dist_to_gate(board: Board, piece) -> int:
    gate_cells = board.gates.get(piece.color_id, set())
    if not gate_cells:
        return 999

    best = 999
    for (r, c) in piece.coords:
        for (gr, gc) in gate_cells:
            d = abs(r - gr) + abs(c - gc)
            if d < best:
                best = d
    return best


def heuristic(board: Board) -> int:
    return sum(dist_to_gate(board, p) for p in board.pieces.values())



# Cost function (ONLY for A*)
def move_cost(board: Board, pid: str, direction: str, next_board: Board) -> int:
    if pid not in next_board.pieces:
        return 0
    if pid not in board.pieces:
        return 2

    before = dist_to_gate(board, board.pieces[pid])
    after = dist_to_gate(next_board, next_board.pieces[pid])

    if after < before:
        return 1
    if after == before:
        return 2
    return 5


# Fast move legality
def _occupied_map(board: Board) -> Dict[Tuple[int, int], str]:
    occ = {cell: "#" for cell in board.obstacles}
    for pid, p in board.pieces.items():
        for cell in p.coords:
            occ[cell] = pid
    return occ


def _can_move_fast(board: Board, occ: Dict[Tuple[int, int], str], pid: str, dname: str) -> bool:
    p = board.pieces.get(pid)
    if p is None or (not p.movable) or p.frozen_for > 0:
        return False

    dr, dc = DIRS[dname]

    if p.move_mode == "horizontal" and dr != 0:
        return False
    if p.move_mode == "vertical" and dc != 0:
        return False

    self_cells = set(p.coords)

    for (r, c) in p.coords:
        nr, nc = r + dr, c + dc
        if nr < 0 or nr >= board.height or nc < 0 or nc >= board.width:
            return False

        if (nr, nc) in occ and (nr, nc) not in self_cells:
            return False

        gate_color = board.gate_cell_color.get((nr, nc))
        if gate_color is not None and gate_color != p.color_id:
            return False

    return True


def apply_move_unchecked_and_exit(board: Board, pid: str, dname: str) -> Board:
    nb = board.move_unchecked(pid, dname)
    p = nb.pieces.get(pid)
    if p is not None and p.ready_to_exit:
        del nb.pieces[pid]
        nb.on_piece_exited()
    return nb


def ordered_neighbors_fast(board: Board, last_move: Optional[Move] = None):
    occ = _occupied_map(board)

    forbid_pid = None
    forbid_dir = None
    if last_move is not None:
        forbid_pid, last_dir = last_move
        forbid_dir = OPPOSITE_DIR.get(last_dir)

    moves = []
    for pid in sorted(board.pieces.keys()):
        for dname in ("up", "left", "right", "down"):
            if forbid_pid is not None and pid == forbid_pid and dname == forbid_dir:
                continue

            if _can_move_fast(board, occ, pid, dname):
                nb = apply_move_unchecked_and_exit(board, pid, dname)

                exited = 1 if len(nb.pieces) < len(board.pieces) else 0
                p_after = nb.pieces.get(pid)
                gate_score = dist_to_gate(nb, p_after) if p_after is not None else -1

                moves.append((
                    -exited,                 
                    DIR_PRIORITY[dname],    
                    gate_score,              
                    pid, dname, nb
                ))

    moves.sort()
    for _, _, _, pid, dname, nb in moves:
        yield pid, dname, nb


# Path reconstruction
def reconstruct_path(parent: Dict[tuple, Tuple[Optional[tuple], Optional[Move]]], goal_key: tuple) -> List[Move]:
    path: List[Move] = []
    k = goal_key
    while True:
        prev_k, mv = parent[k]
        if prev_k is None or mv is None:
            break
        path.append(mv)
        k = prev_k
    path.reverse()
    return path


# BFS
def bfs_solve(start: Board, max_states: int = 10_000_000):
    skey = state_key(start)
    if start.is_goal():
        return [], 0

    visited = {skey}
    parent: Dict[tuple, Tuple[Optional[tuple], Optional[Move]]] = {skey: (None, None)}

    q = deque([(start, skey)])
    explored = 0

    while q:
        board, bkey = q.popleft()

        for pid, d, nb in ordered_neighbors_fast(board):
            nkey = state_key(nb)
            if nkey in visited:
                continue

            visited.add(nkey)
            parent[nkey] = (bkey, (pid, d))
            explored += 1

            if nb.is_goal():
                return reconstruct_path(parent, nkey), explored

            if explored >= max_states:
                return None, explored

            q.append((nb, nkey))

    return None, explored


# DFS iterative
def dfs_solve(start: Board, max_depth: int = 5000, max_states: int = 5_000_000):
    start_key = state_key(start)

    stack = [(start, [], 0, None)]
    best_depth: Dict[tuple, int] = {start_key: 0}
    explored = 0

    while stack:
        board, path, depth, last_move = stack.pop()

        if board.is_goal():
            return path, explored
        if depth >= max_depth:
            continue

        nbrs = []
        for pid, d, nb in ordered_neighbors_fast(board, last_move=last_move):
            k = state_key(nb)
            nd = depth + 1
            old = best_depth.get(k)
            if old is not None and old <= nd:
                continue
            best_depth[k] = nd
            nbrs.append((pid, d, nb))

        for pid, d, nb in reversed(nbrs):
            stack.append((nb, path + [(pid, d)], depth + 1, (pid, d)))
            explored += 1
            if explored >= max_states:
                return None, explored

    return None, explored


# DFS recursive 
def dfs_recursive_helper(
    board: Board,
    path: List[Move],
    depth: int,
    depth_limit: int,
    counter: List[int],
    max_states: int,
    best_depth: Dict[tuple, int],
    last_move: Optional[Move],
    progress_every: int,
):
    if board.is_goal():
        return list(path)

    if depth >= depth_limit or counter[0] >= max_states:
        return None

    if counter[0] > 0 and (counter[0] % progress_every) == 0:
        print(f"[DFS-REC] explored={counter[0]} depth={depth} limit={depth_limit} pieces={len(board.pieces)}", flush=True)

    for pid, d, nb in ordered_neighbors_fast(board, last_move=last_move):
        key = state_key(nb)
        nd = depth + 1

        old = best_depth.get(key)
        if old is not None and old <= nd:
            continue

        best_depth[key] = nd
        path.append((pid, d))
        counter[0] += 1

        sol = dfs_recursive_helper(
            nb, path, nd, depth_limit, counter, max_states, best_depth,
            last_move=(pid, d),
            progress_every=progress_every,
        )
        if sol is not None:
            return sol

        path.pop()

    return None


def dfs_recursive_solve(
    start: Board,
    max_depth: int = 20000,
    max_states: int = 5_000_000,
    start_depth_limit: int = 200,
    depth_step: int = 200,
    progress_every: int = 50_000,
):
    
    if start.is_goal():
        return [], 0

    safe_limit = min(30000, max(5000, start_depth_limit + 2000))
    if sys.getrecursionlimit() < safe_limit:
        sys.setrecursionlimit(safe_limit)

    counter = [0]
    best_depth: Dict[tuple, int] = {state_key(start): 0}

    depth_limit = start_depth_limit
    while depth_limit <= max_depth and counter[0] < max_states:
        print(f"[DFS-REC] Starting depth_limit={depth_limit} explored={counter[0]}", flush=True)

        path: List[Move] = []
        sol = dfs_recursive_helper(
            start, path, 0, depth_limit, counter, max_states, best_depth,
            last_move=None,
            progress_every=progress_every,
        )
        if sol is not None:
            return sol, counter[0]

        depth_limit += depth_step

    return None, counter[0]



# UCS
def ucs_solve(start: Board, max_states: int = 20_000_000):
    skey = state_key(start)
    if start.is_goal():
        return [], 0

    g_cost: Dict[tuple, int] = {skey: 0}
    parent: Dict[tuple, Tuple[Optional[tuple], Optional[Move]]] = {skey: (None, None)}

    q = deque([start])
    explored = 0

    while q:
        board = q.popleft()
        bkey = state_key(board)
        g = g_cost[bkey]

        if board.is_goal():
            return reconstruct_path(parent, bkey), explored

        for pid, d, nb in ordered_neighbors_fast(board):
            explored += 1
            if explored >= max_states:
                return None, explored

            nkey = state_key(nb)
            ng = g + 1

            old = g_cost.get(nkey)
            if old is not None and old <= ng:
                continue

            g_cost[nkey] = ng
            parent[nkey] = (bkey, (pid, d))
            q.append(nb)

    return None, explored


# A* 
def astar_solve(start: Board, max_states: int = 10_000_000, weight: float = 1.8):
    start_key = state_key(start)
    if start.is_goal():
        return [], 0

    g_cost: Dict[tuple, int] = {start_key: 0}
    parent: Dict[tuple, Tuple[Optional[tuple], Optional[Move]]] = {start_key: (None, None)}

    pq = []
    counter = 0
    h0 = heuristic(start)
    heapq.heappush(pq, (0 + weight * h0, 0, counter, start, start_key))
    explored = 0

    while pq:
        _f, g, _, board, bkey = heapq.heappop(pq)

        if g != g_cost.get(bkey, 10**18):
            continue

        for pid, d, nb in ordered_neighbors_fast(board):
            nkey = state_key(nb)
            step = move_cost(board, pid, d, nb)
            ng = g + step

            old = g_cost.get(nkey)
            if old is not None and old <= ng:
                continue

            g_cost[nkey] = ng
            parent[nkey] = (bkey, (pid, d))
            explored += 1

            if nb.is_goal():
                return reconstruct_path(parent, nkey), explored

            if explored >= max_states:
                return None, explored

            counter += 1
            nf = ng + weight * heuristic(nb)
            heapq.heappush(pq, (nf, ng, counter, nb, nkey))

    return None, explored


# Hill Climbing
def _hill_score(board: Board) -> int:
    PIECE_WEIGHT = 120
    return heuristic(board) + PIECE_WEIGHT * len(board.pieces)


def hill_climb_solve(
    start: Board,
    max_steps: int = 120_000,
    restarts: int = 120,
    restart_walk: int = 80,
    beam_width: int = 20,
    tabu_size: int = 20_000,
    plateau_limit: int = 2_000,
):
    if start.is_goal():
        return [], 0

    explored = 0
    global_best_score = _hill_score(start)

    for attempt in range(restarts):
        rng = random.Random(12345 + attempt)

        board = start
        path: List[Move] = []
        for _ in range(restart_walk):
            moves = list(ordered_neighbors_fast(board))
            if not moves:
                break
            pid, d, nb = rng.choice(moves)
            path.append((pid, d))
            board = nb
            if board.is_goal():
                return path, explored

        beam = [(board, path)]
        tabu_queue = deque(maxlen=tabu_size)
        tabu_set: Set[tuple] = set()

        def tabu_add(k: tuple):
            if k in tabu_set:
                return
            if len(tabu_queue) == tabu_queue.maxlen:
                old = tabu_queue.popleft()
                tabu_set.discard(old)
            tabu_queue.append(k)
            tabu_set.add(k)

        tabu_add(state_key(board))

        best_local_score = _hill_score(board)
        plateau = 0

        for _step in range(max_steps):
            for b, pth in beam:
                if b.is_goal():
                    return pth, explored

            candidates: List[Tuple[int, float, Board, List[Move], tuple]] = []
            for b, pth in beam:
                for pid, d, nb in ordered_neighbors_fast(b):
                    explored += 1
                    nk = state_key(nb)
                    if nk in tabu_set:
                        continue
                    sc = _hill_score(nb)
                    candidates.append((sc, rng.random(), nb, pth + [(pid, d)], nk))

            if not candidates:
                break

            candidates.sort(key=lambda x: (x[0], x[1]))
            next_beam = candidates[:beam_width]

            beam = []
            for sc, _, nb, npath, nk in next_beam:
                tabu_add(nk)
                beam.append((nb, npath))

            best_now = next_beam[0][0]
            if best_now < best_local_score:
                best_local_score = best_now
                plateau = 0
            else:
                plateau += 1

            if best_now < global_best_score:
                global_best_score = best_now

            if plateau >= plateau_limit:
                plateau = 0
                b, pth = rng.choice(beam)
                for _ in range(30):
                    moves = list(ordered_neighbors_fast(b))
                    if not moves:
                        break
                    pid, d, nb = rng.choice(moves)
                    explored += 1
                    nk = state_key(nb)
                    if nk in tabu_set:
                        continue
                    pth = pth + [(pid, d)]
                    b = nb
                    tabu_add(nk)
                    if b.is_goal():
                        return pth, explored
                beam = [(b, pth)]

    return None, explored




def _run_with_peak_memory(fn):
    tracemalloc.start()
    t0 = time.perf_counter()
    result = fn()
    t1 = time.perf_counter()
    _cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    peak_mb = peak / (1024 * 1024)
    return result, (t1 - t0), peak_mb



def print_solution(name: str, path: Optional[List[Move]], explored: int, elapsed: float, peak_mb: float):
    print(f"\n=== {name} ===")
    if path is None:
        print("No solution found.")
        print(f"Total explored states: {explored}")
        print(f"Time: {elapsed:.4f} s")
        print(f"Peak Python memory: {peak_mb:.2f} MB")
        return

    print("Solution path (piece, direction):")
    for i, (pid, d) in enumerate(path, start=1):
        print(f"{i:3d}: {pid} -> {d}")

    print(f"\nNumber of moves in solution: {len(path)}")
    print(f"Total explored states: {explored}")
    print(f"Time: {elapsed:.4f} s")
    print(f"Peak Python memory: {peak_mb:.2f} MB")


def solve_with_algorithm(alg_name: str, level_name: Optional[str] = None):
    board = load_level_by_name(level_name) if level_name else load_selected_level()

    if alg_name == "bfs":
        print("\n=== BFS ===", flush=True)
        (res, elapsed, peak_mb) = _run_with_peak_memory(lambda: bfs_solve(board))
        path, explored = res
        print_solution("BFS", path, explored, elapsed, peak_mb)

    elif alg_name == "dfs":
        print("\n=== DFS (iterative) ===", flush=True)
        (res, elapsed, peak_mb) = _run_with_peak_memory(lambda: dfs_solve(board))
        path, explored = res
        print_solution("DFS (iterative)", path, explored, elapsed, peak_mb)

    elif alg_name == "dfs_rec":
        print("\n=== DFS (recursive) ===", flush=True)
        (res, elapsed, peak_mb) = _run_with_peak_memory(lambda: dfs_recursive_solve(board))
        path, explored = res
        print_solution("DFS (recursive)", path, explored, elapsed, peak_mb)

    elif alg_name == "ucs":
        print("\n=== UCS (Dijkstra) ===", flush=True)
        (res, elapsed, peak_mb) = _run_with_peak_memory(lambda: ucs_solve(board))
        path, explored = res
        print_solution("UCS (Dijkstra)", path, explored, elapsed, peak_mb)

    elif alg_name == "hill":
        print("\n=== Hill Climbing ===", flush=True)
        (res, elapsed, peak_mb) = _run_with_peak_memory(lambda: hill_climb_solve(board))
        path, explored = res
        print_solution("Hill Climbing", path, explored, elapsed, peak_mb)

    elif alg_name == "astar":
        print("\n=== A* (weighted) ===", flush=True)
        (res, elapsed, peak_mb) = _run_with_peak_memory(lambda: astar_solve(board, weight=1.8))
        path, explored = res
        print_solution("A* (weighted)", path, explored, elapsed, peak_mb)

    else:
        print("Unknown algorithm name:", alg_name)
