from PySide6.QtCore import Qt, QRectF, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget


class Canvas(QWidget):
    splitChanged = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(240, 100)
        self.original = QImage()
        self.processed = QImage()
        self.frame = QImage()
        self.mode = 'Compare frame'
        self.split = .5
        self.setAccessibleName('Video preview. Drag to adjust the before and after comparison.')

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor('#101214'))
        image = self.original if self.mode == 'Compare frame' else self.frame
        if image.isNull():
            p.setPen(QColor('#9da5ac'))
            p.drawText(self.rect().adjusted(20, 20, -20, -20), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                       'Your next memory starts here\n\nImport a video to explore its smaller-camera side.')
            return
        size = image.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        rect = QRectF((self.width()-size.width())/2, (self.height()-size.height())/2, size.width(), size.height())
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, self.mode != 'Compare frame')
        p.drawImage(rect, image)
        if self.mode == 'Compare frame' and not self.processed.isNull():
            x = rect.left()+rect.width()*self.split
            p.save()
            p.setClipRect(QRectF(x, rect.top(), rect.right()-x, rect.height()))
            p.drawImage(rect, self.processed)
            p.restore()
            p.setPen(QPen(QColor('#f4f7f5'), 2))
            p.drawLine(int(x), int(rect.top()), int(x), int(rect.bottom()))
            p.setBrush(QColor('#f4f7f5'))
            p.drawEllipse(int(x)-12, int(rect.center().y())-12, 24, 24)
            p.setPen(QColor('#101214'))
            p.drawText(QRectF(x-12, rect.center().y()-12, 24, 24), Qt.AlignmentFlag.AlignCenter, '↔')
            p.setPen(QColor('#ffffff'))
            for text, left in [('ORIGINAL', rect.left()+12), ('REMINICA', rect.right()-92)]:
                label = QRectF(left, rect.top()+12, 82, 24)
                p.fillRect(label, QColor(0, 0, 0, 170))
                p.drawText(label, Qt.AlignmentFlag.AlignCenter, text)

    def mousePressEvent(self, event):
        self.mouseMoveEvent(event)

    def mouseMoveEvent(self, event):
        if self.mode == 'Compare frame' and event.buttons() & Qt.MouseButton.LeftButton and not self.original.isNull():
            size = self.original.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
            left = (self.width()-size.width())/2
            self.split = max(0, min(1, (event.position().x()-left)/size.width()))
            self.splitChanged.emit(self.split)
            self.update()
