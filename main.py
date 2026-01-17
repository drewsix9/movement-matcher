"""
Valorant A/D Strafe Visualizer
Real-time keyboard input capture and timeline visualization for FPS strafe analysis.
"""
import sys
import time
from dataclasses import dataclass, field
from typing import List, Optional
from enum import Enum

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel
)
from PySide6.QtCore import QTimer, Qt, Signal, QObject
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QFont

# ============================================================================
# CONSTANTS
# ============================================================================

CLEAN_OVERLAP_MS = 5
CLEAN_GAP_MS = 25
DATA_RETENTION_MS = 30000  # 30 seconds
FPS = 60
PIXELS_PER_MS = 0.5  # 1px = 2ms
LANE_HEIGHT = 80
LANE_SPACING = 20
GRID_MINOR_INTERVAL_MS = 100
GRID_MAJOR_INTERVAL_MS = 1000

# Colors
COLOR_BG = QColor(18, 18, 18)
COLOR_GRID_MINOR = QColor(40, 40, 40)
COLOR_GRID_MAJOR = QColor(60, 60, 60)
COLOR_TEXT = QColor(200, 200, 200)
COLOR_A_LANE = QColor(255, 140, 0)  # Orange
COLOR_D_LANE = QColor(30, 144, 255)  # Blue
COLOR_MOUSE_LANE = QColor(220, 20, 60)  # Crimson
COLOR_DOT = QColor(255, 255, 255)


# ============================================================================
# DATA MODELS
# ============================================================================

class EventType(Enum):
    DOWN = "down"
    UP = "up"


@dataclass
class Event:
    """Raw keyboard/mouse event with high-precision timestamp"""
    id: int
    t_ms: float
    type: EventType
    key: str  # "A", "D", or "MOUSE"


@dataclass
class Segment:
    """Completed key hold segment (bar on timeline)"""
    key: str
    start_ms: float
    end_ms: float

    @property
    def duration_ms(self) -> float:
        return self.end_ms - self.start_ms


@dataclass
class Transition:
    """A→D or D→A switch analysis"""
    from_key: str
    to_key: str
    release_ms: float
    press_ms: float
    overlap_ms: float
    gap_ms: float

    @property
    def is_clean(self) -> bool:
        return (self.overlap_ms <= CLEAN_OVERLAP_MS and
                self.gap_ms <= CLEAN_GAP_MS)


@dataclass
class Metrics:
    """Summary statistics"""
    clean_switches: int = 0
    total_switches: int = 0
    avg_hold_a_ms: float = 0.0
    avg_hold_d_ms: float = 0.0
    avg_gap_ms: float = 0.0
    avg_overlap_ms: float = 0.0

    @property
    def clean_percentage(self) -> float:
        if self.total_switches == 0:
            return 0.0
        return (self.clean_switches / self.total_switches) * 100


# ============================================================================
# INPUT COLLECTOR
# ============================================================================

class InputCollector(QObject):
    """Captures A/D keyboard input with high-precision timing"""

    event_received = Signal(Event)

    def __init__(self):
        super().__init__()
        self.t0 = None
        self.event_counter = 0
        self.a_down = False
        self.d_down = False
        self.mouse_down = False
        self.recording = False
        self.use_global_hooks = False
        self._keyboard_lib = None
        self._mouse_lib = None

    def start(self):
        """Start capturing input"""
        self.t0 = time.perf_counter()
        self.event_counter = 0
        self.a_down = False
        self.d_down = False
        self.recording = True

        # Try to use global keyboard hooks
        try:
            import keyboard as kb
            self._keyboard_lib = kb
            kb.on_press_key('a', self._on_global_key_down, suppress=False)
            kb.on_press_key('d', self._on_global_key_down, suppress=False)
            kb.on_release_key('a', self._on_global_key_up, suppress=False)
            kb.on_release_key('d', self._on_global_key_up, suppress=False)
            self.use_global_hooks = True
            print("✓ Using global keyboard hooks")
        except (ImportError, Exception) as e:
            print(f"⚠ Global hooks unavailable: {e}")
            print("  Using Qt-based input (app must have focus)")
            self.use_global_hooks = False

        # Try to use global mouse hooks
        try:
            import mouse
            self._mouse_lib = mouse
            mouse.on_click(self._on_global_mouse_click)
            print("✓ Using global mouse hooks")
        except (ImportError, Exception) as e:
            print(f"⚠ Global mouse hooks unavailable: {e}")
            print("  Using Qt-based mouse input (app must have focus)")

    def stop(self):
        """Stop capturing input"""
        self.recording = False
        if self.use_global_hooks and self._keyboard_lib:
            try:
                self._keyboard_lib.unhook_all()
            except:
                pass
        if self._mouse_lib:
            try:
                self._mouse_lib.unhook_all()
            except:
                pass
        # Auto-release any held keys
        if self.a_down:
            self._emit_event(EventType.UP, "A")
        if self.d_down:
            self._emit_event(EventType.UP, "D")

    def reset(self):
        """Reset state"""
        self.stop()
        self.t0 = None
        self.event_counter = 0
        self.a_down = False
        self.d_down = False
        self.mouse_down = False

    def _emit_event(self, event_type: EventType, key: str):
        """Emit a new event with current timestamp"""
        if not self.recording or self.t0 is None:
            return

        t_ms = (time.perf_counter() - self.t0) * 1000
        event = Event(
            id=self.event_counter,
            t_ms=t_ms,
            type=event_type,
            key=key
        )
        self.event_counter += 1
        self.event_received.emit(event)

    def _on_global_key_down(self, event):
        """Global keyboard hook callback"""
        key = event.name.upper()
        if key == 'A' and not self.a_down:
            self.a_down = True
            self._emit_event(EventType.DOWN, "A")
        elif key == 'D' and not self.d_down:
            self.d_down = True
            self._emit_event(EventType.DOWN, "D")

    def _on_global_key_up(self, event):
        """Global keyboard hook callback"""
        key = event.name.upper()
        if key == 'A' and self.a_down:
            self.a_down = False
            self._emit_event(EventType.UP, "A")
        elif key == 'D' and self.d_down:
            self.d_down = False
            self._emit_event(EventType.UP, "D")

    def _on_global_mouse_click(self):
        """Global mouse click callback - each click is an instant event"""
        # Emit instant click event on each mouse down
        self._emit_event(EventType.DOWN, "MOUSE")

    def handle_qt_key_press(self, key: int):
        """Handle Qt keyPressEvent (fallback when no global hooks)"""
        if not self.recording:
            return
        if key == Qt.Key_A and not self.a_down:
            self.a_down = True
            self._emit_event(EventType.DOWN, "A")
        elif key == Qt.Key_D and not self.d_down:
            self.d_down = True
            self._emit_event(EventType.DOWN, "D")

    def handle_qt_key_release(self, key: int):
        """Handle Qt keyReleaseEvent (fallback when no global hooks)"""
        if not self.recording:
            return
        if key == Qt.Key_A and self.a_down:
            self.a_down = False
            self._emit_event(EventType.UP, "A")
        elif key == Qt.Key_D and self.d_down:
            self.d_down = False
            self._emit_event(EventType.UP, "D")

    def handle_qt_mouse_press(self):
        """Handle Qt mousePressEvent (fallback when no global hooks)"""
        if not self.recording:
            return
        # Each click is an instant event
        self._emit_event(EventType.DOWN, "MOUSE")

    def handle_qt_mouse_release(self):
        """Handle Qt mouseReleaseEvent (fallback when no global hooks)"""
        # Mouse release not tracked for instant clicks
        pass


# ============================================================================
# SEGMENT BUILDER
# ============================================================================

class SegmentBuilder(QObject):
    """Converts raw events into segments and computes metrics"""

    segments_updated = Signal()
    metrics_updated = Signal(Metrics)

    def __init__(self):
        super().__init__()
        self.events: List[Event] = []
        self.segments: List[Segment] = []
        self.mouse_clicks: List[float] = []  # Instant click timestamps
        self.open_segment_a: Optional[float] = None
        self.open_segment_d: Optional[float] = None
        self.transitions: List[Transition] = []

        # Track last state for transition detection
        self.last_a_release: Optional[float] = None
        self.last_d_release: Optional[float] = None

    def reset(self):
        """Clear all data"""
        self.events.clear()
        self.segments.clear()
        self.mouse_clicks.clear()
        self.transitions.clear()
        self.open_segment_a = None
        self.open_segment_d = None
        self.last_a_release = None
        self.last_d_release = None

    def add_event(self, event: Event):
        """Process a new event"""
        self.events.append(event)

        if event.type == EventType.DOWN:
            if event.key == "A":
                self.open_segment_a = event.t_ms
                # Check for A press after D release (D→A transition)
                if self.last_d_release is not None:
                    self._analyze_transition(
                        "D", "A", self.last_d_release, event.t_ms)
            elif event.key == "D":
                self.open_segment_d = event.t_ms
                # Check for D press after A release (A→D transition)
                if self.last_a_release is not None:
                    self._analyze_transition(
                        "A", "D", self.last_a_release, event.t_ms)
            elif event.key == "MOUSE":
                # Mouse clicks are instant events, just store the timestamp
                self.mouse_clicks.append(event.t_ms)

        elif event.type == EventType.UP:
            if event.key == "A" and self.open_segment_a is not None:
                segment = Segment(
                    key="A", start_ms=self.open_segment_a, end_ms=event.t_ms)
                self.segments.append(segment)
                self.open_segment_a = None
                self.last_a_release = event.t_ms
            elif event.key == "D" and self.open_segment_d is not None:
                segment = Segment(
                    key="D", start_ms=self.open_segment_d, end_ms=event.t_ms)
                self.segments.append(segment)
                self.open_segment_d = None
                self.last_d_release = event.t_ms

        self.segments_updated.emit()
        self._update_metrics()

    def _analyze_transition(self, from_key: str, to_key: str, release_ms: float, press_ms: float):
        """Analyze a key switch transition"""
        gap_ms = max(0, press_ms - release_ms)

        # Check for overlap: did we press new key before releasing old one?
        overlap_ms = 0
        if gap_ms < 0:  # Negative gap means overlap
            overlap_ms = abs(gap_ms)
            gap_ms = 0

        transition = Transition(
            from_key=from_key,
            to_key=to_key,
            release_ms=release_ms,
            press_ms=press_ms,
            overlap_ms=overlap_ms,
            gap_ms=gap_ms
        )
        self.transitions.append(transition)

    def _update_metrics(self):
        """Compute and emit current metrics"""
        metrics = Metrics()

        # Switch metrics
        metrics.total_switches = len(self.transitions)
        metrics.clean_switches = sum(1 for t in self.transitions if t.is_clean)

        if self.transitions:
            metrics.avg_gap_ms = sum(
                t.gap_ms for t in self.transitions) / len(self.transitions)
            metrics.avg_overlap_ms = sum(
                t.overlap_ms for t in self.transitions) / len(self.transitions)

        # Hold duration metrics
        a_segments = [s for s in self.segments if s.key == "A"]
        d_segments = [s for s in self.segments if s.key == "D"]

        if a_segments:
            metrics.avg_hold_a_ms = sum(
                s.duration_ms for s in a_segments) / len(a_segments)
        if d_segments:
            metrics.avg_hold_d_ms = sum(
                s.duration_ms for s in d_segments) / len(d_segments)

        self.metrics_updated.emit(metrics)

    def prune_old_data(self, current_time_ms: float):
        """Remove data older than DATA_RETENTION_MS"""
        cutoff = current_time_ms - DATA_RETENTION_MS

        self.events = [e for e in self.events if e.t_ms > cutoff]
        self.segments = [s for s in self.segments if s.end_ms > cutoff]
        self.mouse_clicks = [t for t in self.mouse_clicks if t > cutoff]
        self.transitions = [t for t in self.transitions if t.press_ms > cutoff]

        self._update_metrics()


# ============================================================================
# TIMELINE RENDERER
# ============================================================================

class TimelineRenderer(QWidget):
    """Renders the scrolling timeline with segments and grid"""

    def __init__(self, segment_builder: SegmentBuilder):
        super().__init__()
        self.segment_builder = segment_builder
        self.current_time_ms = 0
        self.setMinimumSize(800, 220)
        self.setFocusPolicy(Qt.StrongFocus)

    def update_time(self, t_ms: float):
        """Update current time and trigger repaint"""
        self.current_time_ms = t_ms
        self.update()

    def paintEvent(self, event):
        """Render the timeline"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        width = self.width()
        height = self.height()

        # Background
        painter.fillRect(0, 0, width, height, COLOR_BG)

        # Calculate view window
        now_x = int(width * 0.8)  # "Now" cursor at 80% of width
        view_start_ms = self.current_time_ms - (now_x / PIXELS_PER_MS)
        view_end_ms = self.current_time_ms + ((width - now_x) / PIXELS_PER_MS)

        # Draw grid
        self._draw_grid(painter, width, height,
                        view_start_ms, view_end_ms, now_x)

        # Draw lanes
        lane_y_a = 40
        lane_y_d = lane_y_a + LANE_HEIGHT + LANE_SPACING
        lane_y_mouse = lane_y_d + LANE_HEIGHT + LANE_SPACING

        # Draw segments (bars)
        self._draw_segments(painter, view_start_ms, now_x,
                            lane_y_a, lane_y_d, lane_y_mouse)

        # Draw open segments
        self._draw_open_segments(
            painter, now_x, lane_y_a, lane_y_d, lane_y_mouse)

        # Draw "now" cursor
        painter.setPen(QPen(COLOR_TEXT, 2))
        painter.drawLine(now_x, 0, now_x, height)

    def _draw_grid(self, painter: QPainter, width: int, height: int,
                   view_start_ms: float, view_end_ms: float, now_x: int):
        """Draw grid lines and time labels"""
        # Minor grid (100ms)
        painter.setPen(QPen(COLOR_GRID_MINOR, 1))
        t = int(view_start_ms / GRID_MINOR_INTERVAL_MS) * \
            GRID_MINOR_INTERVAL_MS
        while t <= view_end_ms:
            x = now_x + int((t - self.current_time_ms) * PIXELS_PER_MS)
            if 0 <= x <= width:
                painter.drawLine(x, 0, x, height)
            t += GRID_MINOR_INTERVAL_MS

        # Major grid (1s) with labels
        painter.setPen(QPen(COLOR_GRID_MAJOR, 1))
        font = QFont("Consolas", 9)
        painter.setFont(font)
        t = int(view_start_ms / GRID_MAJOR_INTERVAL_MS) * \
            GRID_MAJOR_INTERVAL_MS
        while t <= view_end_ms:
            x = now_x + int((t - self.current_time_ms) * PIXELS_PER_MS)
            if 0 <= x <= width:
                painter.drawLine(x, 0, x, height)
                label = f"{t/1000:.1f}s"
                painter.drawText(x + 3, 15, label)
            t += GRID_MAJOR_INTERVAL_MS

    def _draw_segments(self, painter: QPainter, view_start_ms: float,
                       now_x: int, lane_y_a: int, lane_y_d: int, lane_y_mouse: int):
        """Draw completed segments as rounded rectangles and mouse clicks as dots"""
        # Draw A and D segments with bars and dots
        for seg in self.segment_builder.segments:
            if seg.end_ms < view_start_ms:
                continue

            x1 = now_x + \
                int((seg.start_ms - self.current_time_ms) * PIXELS_PER_MS)
            x2 = now_x + \
                int((seg.end_ms - self.current_time_ms) * PIXELS_PER_MS)
            width = max(1, x2 - x1)

            if seg.key == "A":
                y = lane_y_a
                color = COLOR_A_LANE
            elif seg.key == "D":
                y = lane_y_d
                color = COLOR_D_LANE
            else:
                continue  # Skip mouse segments (handled separately)

            # Draw bar
            painter.setBrush(QBrush(color))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(x1, y, width, LANE_HEIGHT, 8, 8)

            # Draw keydown dot
            painter.setBrush(QBrush(COLOR_DOT))
            dot_y = y + LANE_HEIGHT // 2
            painter.drawEllipse(x1 - 3, dot_y - 3, 6, 6)

        # Draw mouse clicks as individual dots (no segments)
        painter.setBrush(QBrush(COLOR_DOT))
        dot_y = (lane_y_a + LANE_HEIGHT + lane_y_d) // 2
        for click_ms in self.segment_builder.mouse_clicks:
            if click_ms < view_start_ms:
                continue
            x = now_x + int((click_ms - self.current_time_ms) * PIXELS_PER_MS)
            painter.drawEllipse(x - 6, dot_y - 6, 12, 12)

    def _draw_open_segments(self, painter: QPainter, now_x: int,
                            lane_y_a: int, lane_y_d: int, lane_y_mouse: int):
        """Draw currently held keys/buttons as open-ended bars"""
        if self.segment_builder.open_segment_a is not None:
            start_ms = self.segment_builder.open_segment_a
            x1 = now_x + int((start_ms - self.current_time_ms) * PIXELS_PER_MS)
            width = max(1, now_x - x1)

            painter.setBrush(QBrush(COLOR_A_LANE))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(x1, lane_y_a, width, LANE_HEIGHT, 8, 8)

            painter.setBrush(QBrush(COLOR_DOT))
            painter.drawEllipse(x1 - 3, lane_y_a + LANE_HEIGHT // 2 - 3, 6, 6)

        if self.segment_builder.open_segment_d is not None:
            start_ms = self.segment_builder.open_segment_d
            x1 = now_x + int((start_ms - self.current_time_ms) * PIXELS_PER_MS)
            width = max(1, now_x - x1)

            painter.setBrush(QBrush(COLOR_D_LANE))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(x1, lane_y_d, width, LANE_HEIGHT, 8, 8)

            painter.setBrush(QBrush(COLOR_DOT))
            painter.drawEllipse(x1 - 3, lane_y_d + LANE_HEIGHT // 2 - 3, 6, 6)


# ============================================================================
# MAIN WINDOW
# ============================================================================

class MainWindow(QMainWindow):
    """Main application window with controls and HUD"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Valorant A/D Strafe Visualizer")
        self.setMinimumSize(850, 320)
        self.resize(880, 350)  # Compact size for vertical monitor

        # Core components
        self.input_collector = InputCollector()
        self.segment_builder = SegmentBuilder()
        self.renderer = TimelineRenderer(self.segment_builder)

        # State
        self.recording = False
        self.current_metrics = Metrics()

        # Timer for updates
        self.update_timer = QTimer()
        self.update_timer.setInterval(int(1000 / FPS))
        self.update_timer.timeout.connect(self._on_timer_update)

        # Connect signals
        self.input_collector.event_received.connect(
            self.segment_builder.add_event)
        self.segment_builder.metrics_updated.connect(self._on_metrics_updated)

        # Setup UI
        self._setup_ui()

        # Start timer
        self.update_timer.start()

    def _setup_ui(self):
        """Build the UI layout"""
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(10, 10, 10, 10)

        # Control bar
        control_layout = QHBoxLayout()

        self.btn_start = QPushButton("Start")
        self.btn_start.clicked.connect(self._on_start)
        self.btn_stop = QPushButton("Stop")
        self.btn_stop.clicked.connect(self._on_stop)
        self.btn_stop.setEnabled(False)
        self.btn_reset = QPushButton("Reset")
        self.btn_reset.clicked.connect(self._on_reset)

        self.lbl_status = QLabel("● Ready")
        self.lbl_status.setStyleSheet("color: #888; font-weight: bold;")

        control_layout.addWidget(self.btn_start)
        control_layout.addWidget(self.btn_stop)
        control_layout.addWidget(self.btn_reset)
        control_layout.addSpacing(20)
        control_layout.addWidget(self.lbl_status)
        control_layout.addStretch()

        # Metrics HUD
        self.lbl_metrics = QLabel()
        self.lbl_metrics.setStyleSheet(
            "color: #ccc; font-family: Consolas; font-size: 11pt;")
        self._update_metrics_display()

        # Add to layout
        layout.addLayout(control_layout)
        layout.addWidget(self.lbl_metrics)
        layout.addWidget(self.renderer, stretch=1)

    def _on_start(self):
        """Start recording"""
        self.recording = True
        self.input_collector.start()
        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.lbl_status.setText("● Recording")
        self.lbl_status.setStyleSheet("color: #ff4444; font-weight: bold;")

    def _on_stop(self):
        """Stop recording and clear all data"""
        self.recording = False
        self.input_collector.stop()
        self.segment_builder.reset()
        self.current_metrics = Metrics()
        self._update_metrics_display()
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.lbl_status.setText("● Paused")
        self.lbl_status.setStyleSheet("color: #ffaa00; font-weight: bold;")

    def _on_reset(self):
        """Reset all data"""
        was_recording = self.recording
        if was_recording:
            self._on_stop()

        self.input_collector.reset()
        self.segment_builder.reset()
        self.current_metrics = Metrics()
        self._update_metrics_display()

        self.lbl_status.setText("● Ready")
        self.lbl_status.setStyleSheet("color: #888; font-weight: bold;")

    def _on_timer_update(self):
        """Update timeline rendering"""
        if self.recording and self.input_collector.t0 is not None:
            current_time_ms = (time.perf_counter() -
                               self.input_collector.t0) * 1000
            self.renderer.update_time(current_time_ms)

            # Prune old data periodically
            if int(current_time_ms) % 5000 < 100:  # Every ~5 seconds
                self.segment_builder.prune_old_data(current_time_ms)
        else:
            self.renderer.update()

    def _on_metrics_updated(self, metrics: Metrics):
        """Update metrics display"""
        self.current_metrics = metrics
        self._update_metrics_display()

    def _update_metrics_display(self):
        """Refresh metrics HUD text"""
        m = self.current_metrics
        text = (f"Clean Switches: {m.clean_percentage:.1f}% ({m.clean_switches}/{m.total_switches})  |  "
                f"Avg Hold: A={m.avg_hold_a_ms:.0f}ms  D={m.avg_hold_d_ms:.0f}ms  |  "
                f"Avg Gap: {m.avg_gap_ms:.1f}ms  |  Avg Overlap: {m.avg_overlap_ms:.1f}ms")
        self.lbl_metrics.setText(text)

    def keyPressEvent(self, event):
        """Handle keyboard input (fallback when no global hooks)"""
        if not self.input_collector.use_global_hooks:
            self.input_collector.handle_qt_key_press(event.key())
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        """Handle keyboard input (fallback when no global hooks)"""
        if not self.input_collector.use_global_hooks and not event.isAutoRepeat():
            self.input_collector.handle_qt_key_release(event.key())
        super().keyReleaseEvent(event)

    def mousePressEvent(self, event):
        """Handle mouse input (fallback when no global hooks)"""
        if event.button() == Qt.LeftButton and self.input_collector._mouse_lib is None:
            self.input_collector.handle_qt_mouse_press()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        """Handle mouse input (fallback when no global hooks)"""
        if event.button() == Qt.LeftButton and self.input_collector._mouse_lib is None:
            self.input_collector.handle_qt_mouse_release()
        super().mouseReleaseEvent(event)


# ============================================================================
# MAIN
# ============================================================================

def main():
    app = QApplication(sys.argv)

    # Dark theme
    app.setStyle("Fusion")

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
