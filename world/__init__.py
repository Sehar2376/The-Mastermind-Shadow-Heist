"""The grid world: tiles, the player's movement and collision, and the infected enemies.

Pure logic: nothing here imports Pygame or Panda3D, so every rule can be unit tested without a window.
It reuses the project's own data structures and searches (ds/ and ai/pathfinding.py):
    A*        the infected walk to a target around walls                (GridGraph)
    BFS       the area an infected searches after losing you            (bfs_distances)
    Dijkstra  how far a noise carries around corners                    (SoundGraph, dijkstra_costs)
    Queue     noise events waiting to be heard                          (ds.queue.Queue)
    Circular list   an infected's patrol route                          (ds.circular_list)
"""
