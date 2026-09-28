"""The `annotate` mode: draw a rectangle around each piece on the scene photos
and pick its shape. Labels are saved next to each image in YOLO text format
(`class cx cy w h`, normalised), ready to train a detector.

Not exercised against real photos yet — see docs/etape-1-enregistrement.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from robot_control.modes.photo import SHAPES

MIN_BOX_SIZE_PX = 8
COLORS = [(0, 255, 0), (255, 128, 0), (0, 200, 255), (255, 0, 255)]


@dataclass
class Box:
    class_id: int
    x1: float
    y1: float
    x2: float
    y2: float


def normalize_box(start: tuple[int, int], end: tuple[int, int]) -> tuple[int, int, int, int]:
    return min(start[0], end[0]), min(start[1], end[1]), max(start[0], end[0]), max(start[1], end[1])


def yolo_line(box: Box, width: int, height: int) -> str:
    cx = (box.x1 + box.x2) / 2 / width
    cy = (box.y1 + box.y2) / 2 / height
    w = (box.x2 - box.x1) / width
    h = (box.y2 - box.y1) / height
    return f"{box.class_id} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}"


def save_boxes(path: Path, boxes: list[Box], width: int, height: int) -> None:
    lines = [yolo_line(box, width, height) for box in boxes]
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def load_boxes(path: Path, width: int, height: int) -> list[Box]:
    if not path.exists():
        return []
    boxes = []
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) != 5:
            continue
        class_id, cx, cy, w, h = int(parts[0]), *map(float, parts[1:])
        boxes.append(Box(class_id, (cx - w / 2) * width, (cy - h / 2) * height,
                         (cx + w / 2) * width, (cy + h / 2) * height))
    return boxes


def run_annotate(folder: Path) -> int:
    import cv2

    images = sorted(folder.glob("*.jpg"))
    if not images:
        print(f"Aucune photo dans {folder}. Prenez d'abord des scènes avec le Mode Photo (touche m).")
        return 1
    (folder / "classes.txt").write_text("\n".join(SHAPES) + "\n", encoding="utf-8")

    unlabeled = [i for i, image in enumerate(images) if not image.with_suffix(".txt").exists()]
    index = unlabeled[0] if unlabeled else 0
    print(
        f"{len(images)} photos, {len(unlabeled)} pas encore annotées.\n"
        "  souris   tracer un rectangle autour d'une pièce\n"
        "  1-4      forme : " + ", ".join(f"{i + 1}={name}" for i, name in enumerate(SHAPES)) + "\n"
        "  u        annuler le dernier rectangle\n"
        "  ESPACE   enregistrer et photo suivante      b  enregistrer et photo précédente\n"
        "  q        enregistrer et quitter"
    )

    state = {"class": 0, "start": None, "current": None, "boxes": []}

    def on_mouse(event, x, y, _flags, _param):
        if event == cv2.EVENT_LBUTTONDOWN:
            state["start"], state["current"] = (x, y), (x, y)
        elif event == cv2.EVENT_MOUSEMOVE and state["start"]:
            state["current"] = (x, y)
        elif event == cv2.EVENT_LBUTTONUP and state["start"]:
            x1, y1, x2, y2 = normalize_box(state["start"], (x, y))
            if x2 - x1 >= MIN_BOX_SIZE_PX and y2 - y1 >= MIN_BOX_SIZE_PX:
                state["boxes"].append(Box(state["class"], x1, y1, x2, y2))
            state["start"] = state["current"] = None

    cv2.namedWindow("Annotation")
    cv2.setMouseCallback("Annotation", on_mouse)
    loaded_index = -1
    frame = None
    try:
        while 0 <= index < len(images):
            if loaded_index != index:
                frame = cv2.imread(str(images[index]))
                state["boxes"] = load_boxes(images[index].with_suffix(".txt"), frame.shape[1], frame.shape[0])
                loaded_index = index
            height, width = frame.shape[:2]

            view = frame.copy()
            for box in state["boxes"]:
                color = COLORS[box.class_id % len(COLORS)]
                cv2.rectangle(view, (int(box.x1), int(box.y1)), (int(box.x2), int(box.y2)), color, 2)
                cv2.putText(view, SHAPES[box.class_id], (int(box.x1), max(int(box.y1) - 5, 12)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
            if state["start"] and state["current"]:
                cv2.rectangle(view, state["start"], state["current"], COLORS[state["class"]], 1)
            cv2.putText(view, f"{index + 1}/{len(images)}  forme: {SHAPES[state['class']]}  ({len(state['boxes'])} pieces)",
                        (8, height - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            cv2.imshow("Annotation", view)

            key = cv2.waitKey(20) & 0xFF
            if key == 27 or cv2.getWindowProperty("Annotation", cv2.WND_PROP_VISIBLE) < 1:
                key = ord("q")
            if key in (ord("1"), ord("2"), ord("3"), ord("4")):
                state["class"] = key - ord("1")
            elif key == ord("u") and state["boxes"]:
                state["boxes"].pop()
            elif key in (ord(" "), ord("b"), ord("q")):
                save_boxes(images[index].with_suffix(".txt"), state["boxes"], width, height)
                if key == ord("q"):
                    break
                index += 1 if key == ord(" ") else -1
    finally:
        cv2.destroyAllWindows()
    return 0
