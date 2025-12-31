import os
from gui import run_gui
from solver import solve_with_algorithm, list_levels


def pick_level_name():
    files = list_levels()
    print("\nAvailable levels:")
    for i, f in enumerate(files, start=1):
        print(f"{i}) {f}")

    s = input(f"Choose level [1-{len(files)}] (default 1): ").strip()
    if not s:
        return files[0]

    if s.isdigit():
        idx = int(s)
        if 1 <= idx <= len(files):
            return files[idx - 1]

    print("Invalid choice, using default level 1.")
    return files[0]


def main():
    print("=== Unblock Jam ===")
    print("Choose mode:")
    print("1) Play manually (GUI)")
    print("2) Solve automatically with BFS")
    print("3) Solve automatically with DFS (iterative)")
    print("4) Solve automatically with DFS (recursive)")
    print("5) Solve automatically with UCS (Dijkstra / cost)")
    print("6) Solve automatically with Hill Climbing (heuristic)")
    print("7) Solve automatically with A* (cost + heuristic)")


    choice = input("Enter your choice [1-7] (default 1): ").strip() or "1"

    level_name = pick_level_name()
    os.environ["UNBLOCK_JAM_LEVEL"] = level_name

    if choice == "1":
        run_gui()
    elif choice == "2":
        solve_with_algorithm("bfs", level_name)
    elif choice == "3":
        solve_with_algorithm("dfs", level_name)
    elif choice == "4":
        solve_with_algorithm("dfs_rec", level_name)
    elif choice == "5":
        solve_with_algorithm("ucs", level_name)
    elif choice == "6":
        solve_with_algorithm("hill", level_name)
    elif choice == "7":
        solve_with_algorithm("astar", level_name)
    else:
        print("Unknown choice, starting GUI.")
        run_gui()


if __name__ == "__main__":
    main()
