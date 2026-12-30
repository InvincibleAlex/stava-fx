import math
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLabel, QSizePolicy
from PyQt6.QtCore import Qt, pyqtSignal, QRectF, QVariantAnimation, QEasingCurve, QEvent
from PyQt6.QtGui import QPainter, QColor, QPen, QFont, QConicalGradient, QPalette

class KnobGraphic(QWidget):
    value_changed = pyqtSignal(float)

    def __init__(self, title, min_val, max_val, step=1.0, parent=None):
        super().__init__(parent)
        self.min_val = float(min_val)
        self.max_val = float(max_val)
        self.step = float(step)
        self.title = title
        self._value = 0.0
        self._anim_value = 0.0 # Valoarea vizuală
        self.inner_color = QColor("#1C1C1C")
        self.border_color = QColor("#333333")
        
        # Unghiurile pentru arcul de cerc (270 de grade)
        # MODIFICAT: Start 225 (Stânga Jos), Span -270 (Sens Orar -> Dreapta Jos)
        self.start_angle = 225
        self.span_angle = -270

        self.setMinimumSize(100, 100) # Un minim mult mai mare pentru grafică

        # Variabile pentru interacțiunea cu mouse-ul
        self.is_dragging = False
        self.drag_start_y = 0
        self.drag_start_value = 0.0
        
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_colors(self, inner_col, border_col):
        self.inner_color = QColor(inner_col)
        self.border_color = QColor(border_col)
        self.update()

    def setValue(self, value, update_visual=True):
        clamped_value = max(self.min_val, min(self.max_val, value))
        if self._value != clamped_value:
            self._value = clamped_value
            self.value_changed.emit(self._value)
        if update_visual:
            self.set_anim_value(clamped_value)

    def set_anim_value(self, val):
        self._anim_value = val
        self.update()

    def value(self):
        return self._value

    def value_to_angle(self, value):
        value_ratio = (value - self.min_val) / (self.max_val - self.min_val)
        return self.start_angle + value_ratio * self.span_angle

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        side = min(self.width(), self.height()) - 10
        if side < 10: side = 10
        
        # Center the knob
        x = (self.width() - side) / 2
        y = (self.height() - side) / 2
        rect = QRectF(x, y, side, side)
        
        pen_width = 4 # Linie foarte subțire
        draw_rect = rect.adjusted(pen_width / 2, pen_width / 2, -pen_width / 2, -pen_width / 2)

        # 1. Desenare fundal arc (groove)
        pen = QPen(QColor("#333333"))
        pen.setWidth(pen_width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawArc(draw_rect, int(self.start_angle * 16), int(self.span_angle * 16))

        # 2. Desenare arc activ (fill)
        current_angle = self.value_to_angle(self._anim_value)
        
        # Dacă avem interval bipolar (ex: -15 la +15), desenăm din zero (centru)
        if self.min_val < 0 < self.max_val:
            zero_angle = self.value_to_angle(0)
            start_draw_angle = zero_angle
            fill_span = current_angle - zero_angle
        else:
            # Comportament clasic (de la minim)
            start_draw_angle = self.start_angle
            fill_span = current_angle - self.start_angle
        
        if abs(fill_span) > 0:
            gradient = QConicalGradient(rect.center(), 90)
            if "BASS" in self.title.upper():
                gradient.setColorAt(0.35, QColor("#FFD700"))
                gradient.setColorAt(0.65, QColor("#FFA500"))
            else: # Treble
                gradient.setColorAt(0.35, QColor("#00BFFF"))
                gradient.setColorAt(0.65, QColor("#1E90FF"))

            pen.setBrush(gradient)
            painter.setPen(pen)
            painter.drawArc(draw_rect, int(start_draw_angle * 16), int(fill_span * 16))

        # 3. Desenare corp knob (cercul interior)
        gap = 10 # Spațiu între arcul subțire și corpul knob-ului
        inner_rect = draw_rect.adjusted(gap, gap, -gap, -gap)
        painter.setPen(QPen(self.border_color, 2))
        painter.setBrush(self.inner_color)
        painter.drawEllipse(inner_rect)

        # 4. Desenare indicator pe knob
        indicator_radius = inner_rect.width() / 2 - 10
        indicator_angle_rad = math.radians(-current_angle)
        ix = inner_rect.center().x() + indicator_radius * math.cos(indicator_angle_rad)
        iy = inner_rect.center().y() + indicator_radius * math.sin(indicator_angle_rad)
        
        painter.save()
        painter.translate(ix, iy)
        painter.rotate(-current_angle) # Rotim indicatorul radial (spre exterior)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#888888"))
        painter.drawRoundedRect(QRectF(-8, -2, 16, 4), 2, 2)
        painter.restore()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.is_dragging = True
            self.drag_start_y = event.position().y()
            self.drag_start_value = self._value
            event.accept()

    def mouseMoveEvent(self, event):
        if self.is_dragging:
            dy = self.drag_start_y - event.position().y()
            sensitivity = 200
            dv = (dy / sensitivity) * (self.max_val - self.min_val)
            self.setValue(self.drag_start_value + dv)
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.is_dragging = False
            event.accept()

    def wheelEvent(self, event):
        # Scroll cu pas definit (default 1.0, custom pentru Tempo 0.1)
        if event.angleDelta().y() > 0:
            self.setValue(self._value + self.step)
        else:
            self.setValue(self._value - self.step)
        event.accept()
