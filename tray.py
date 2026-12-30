import sys
import ctypes
from pathlib import Path
from PyQt6.QtCore import Qt, QTimer, QRectF, QPoint
from PyQt6.QtGui import QIcon, QPainter, QColor, QPixmap, QPen, QCursor
from PyQt6.QtWidgets import (QApplication,QWidget,QLabel,QHBoxLayout,QVBoxLayout,
    QPushButton,QSlider,QMenu,QSystemTrayIcon,QComboBox,QInputDialog,QMessageBox,
    QFrame,QStyle)
from PyQt6.QtNetwork import QLocalServer,QLocalSocket
from controls import DEFAULT, FLAT, PRIMARY, Store, devices
from knobs import KnobGraphic

STYLE="""
QWidget{background:#121419;color:#eef1f7;font:14px 'Segoe UI';}
QFrame#panel{border:1px solid #393d46;border-radius:17px}
QLabel{background:transparent}
QLabel#brand{font:800 21px 'Segoe UI';letter-spacing:1px}
QLabel#muted{color:#a7afbe;font-size:12px}
QPushButton,QComboBox,QLineEdit{background:#21252d;border:1px solid #303642;border-radius:8px;
 padding:7px 12px;font-weight:600;}
QPushButton:hover,QComboBox:hover{background:#303644}
QPushButton:checked{background:#273c52;border-color:#528ec5;color:#aad8ff}
QPushButton#power:checked{background:#14362e;color:#73e7bd;border-color:#236048}
QPushButton#close{background:transparent;color:#aab1bf;font:20px 'Segoe UI';border:none;padding:2px 6px}
QPushButton#close:hover{color:white;background:#492631}
QComboBox QAbstractItemView,QMenu{background:#20232b;selection-background-color:#324969;padding:6px}
QMenu::item{padding:7px 16px}
QMenu::item:selected{background:#324969}
QSlider::groove:vertical{background:#393f4a;width:4px;border-radius:2px}
QSlider::add-page:vertical{background:#559bdb;border-radius:2px}
QSlider::handle:vertical{background:#e8eff8;border:1px solid #8392a7;height:10px;margin:0 -7px;border-radius:4px}
QSlider#pre::add-page:vertical{background:#eaa641}
"""
def icon():
    pm=QPixmap(64,64)
    pm.fill(Qt.GlobalColor.transparent)
    p=QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    for x,h,color in [(10,20,'#ffc251'),(25,46,'#ffb239'),(40,30,'#69ccff'),(55,16,'#48a2ff')]:
        p.setPen(QPen(QColor(color),9,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
        p.drawLine(x,32-h//2,x,32+h//2)
    p.end()
    return QIcon(pm)

def row(parent):
    line=QHBoxLayout()
    line.setSpacing(8)
    parent.addLayout(line)
    return line

def label(text='',name=''):
    l=QLabel(text)
    l.setObjectName(name)
    return l

def button(text,fn,check=False):
    b=QPushButton(text)
    b.setCheckable(check)
    b.clicked.connect(fn)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b

class Panel(QFrame):
    def __init__(self,store):
        super().__init__(None,Qt.WindowType.Tool|Qt.WindowType.FramelessWindowHint|Qt.WindowType.WindowStaysOnTopHint)
        self.setObjectName('panel')
        self.setWindowTitle('STAVA FX')
        self.store=store
        self.loading=True
        self.outputs={}
        self.current=self.selected=''
        self.anchor=None
        self.saveTimer=QTimer(self,singleShot=True,interval=180)
        self.saveTimer.timeout.connect(self.persist)
        body=QVBoxLayout(self)
        body.setContentsMargins(20,16,20,18)
        body.setSpacing(12)
        top=row(body)
        top.addWidget(label('STAVA  FX','brand'))
        top.addStretch()
        self.power=button('On',self.edit,True)
        self.power.setObjectName('power')
        top.addWidget(self.power)
        close=button('×',self.hide)
        close.setObjectName('close')
        top.addWidget(close)
        modes=row(body)
        self.modes=[]
        for i,title in enumerate(['Global','Per device']):
            b=button(title,lambda _,i=i:self.mode(bool(i)),True)
            modes.addWidget(b,1)
            self.modes.append(b)
        self.output=QComboBox()
        self.output.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.output.activated.connect(self.choose)
        body.addWidget(self.output)
        self.scope=label('','muted')
        self.scope.setWordWrap(True)
        body.addWidget(self.scope)
        self.attach=button('Connect this output',self.connectDevice)
        body.addWidget(self.attach)
        tones=row(body)
        self.knobs=[]
        self.values=[]
        for title,color in [('Bass','#ffbd48'),('Treble','#6bc6ff')]:
            col=QVBoxLayout()
            tones.addLayout(col,1)
            k=KnobGraphic(title,0,100)
            k.setFixedSize(114,114)
            k.set_colors('#20242c','#383e47')
            k.setToolTip('Drag vertically or use the mouse wheel')
            k.value_changed.connect(self.edit)
            col.addWidget(k,0,Qt.AlignmentFlag.AlignCenter)
            v=label()
            v.setStyleSheet('font-weight:600;color:'+color)
            col.addWidget(v,0,Qt.AlignmentFlag.AlignCenter)
            self.knobs.append(k)
            self.values.append(v)
        controls=row(body)
        self.preset=QComboBox()
        self.preset.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.preset.activated.connect(self.applyPreset)
        controls.addWidget(self.preset,1)
        controls.addWidget(button('Save as…',self.savePreset))
        self.presets={'STAVA Original':DEFAULT,'Flat':FLAT,**store.data['presets']}
        self.preset.addItems(['Custom',*self.presets])
        self.expand=button('Equalizer   ▾',self.toggleEq)
        body.addWidget(self.expand)
        self.eq=QWidget()
        eq=QHBoxLayout(self.eq)
        eq.setContentsMargins(0,0,0,0)
        eq.setSpacing(3)
        self.sliders=[]
        self.readouts=[]
        for i,title in enumerate(['Pre','31','62','124','249','498','1k','2k','4k','8k','16k']):
            col=QVBoxLayout()
            eq.addLayout(col,1)
            v=label('0','muted')
            col.addWidget(v,0,Qt.AlignmentFlag.AlignCenter)
            slider=QSlider(Qt.Orientation.Vertical)
            slider.setRange(-24,24)
            slider.setFixedSize(28,145)
            slider.setAccessibleName(title)
            if not i:slider.setObjectName('pre')
            slider.valueChanged.connect(self.edit)
            col.addWidget(slider,0,Qt.AlignmentFlag.AlignCenter)
            col.addWidget(label(title,'muted'),0,Qt.AlignmentFlag.AlignCenter)
            self.sliders.append(slider)
            self.readouts.append(v)
        body.addWidget(self.eq)
        self.eq.hide()
        self.refresh(True)
        self.poll=QTimer(self,interval=2000)
        self.poll.timeout.connect(self.refresh)
        self.poll.start()

    def refresh(self,force=False):
        current,outputs=devices()
        if not force and (current,outputs)==(self.current,self.outputs):return
        if current!=self.current or self.selected not in outputs:
            self.selected=current if current in outputs else next(iter(outputs),'')
        self.current,self.outputs=current,outputs
        self.output.clear()
        for guid,(name,key,status,rate,label_) in outputs.items():
            display=label_ if label_ not in ('Speakers','Headset Earphone','Headphones','Audio') else name
            text=('●  ' if guid==current else '')+display
            if len(text)>35:text=text[:32]+'…'
            self.output.addItem(text,guid)
            self.output.setItemData(self.output.count()-1,f'{name} · {label_} · {status}',Qt.ItemDataRole.ToolTipRole)
        self.output.setCurrentIndex(self.output.findData(self.selected))
        self.load()
        self.sync()

    def choose(self,i):
        self.selected=self.output.itemData(i)
        self.load()

    def load(self):
        per=self.store.data['per']
        for i,b in enumerate(self.modes):b.setChecked(i==per)
        name,key,status,rate,_=self.outputs.get(self.selected,('',None,'No active output',0,''))
        names=[v[0] for v in self.outputs.values() if v[2]=='Connected']
        info=('Only this output' if per else f'All connected outputs ({len(names)})')
        if status!='Connected':info=status
        self.output.setToolTip(name+'  ·  '+status)
        if not per and names and status!='Connected':info+='  ·  Global: '+', '.join(names)
        if self.selected==self.current and status=='Connected':info+='   ·   Default output'
        self.scope.setText(info+('   ·   '+str(rate/1000).rstrip('0').rstrip('.')+' kHz' if rate else ''))
        self.scope.setToolTip(name if per else '\n'.join(names))
        self.attach.setVisible(status=='Available' or (key is not None and key!=PRIMARY))
        self.attach.setText('Disconnect STAVA FX' if key else 'Connect this output…')
        for widget in [*self.knobs,self.eq,self.power,self.preset]:
            widget.setEnabled(status=='Connected' or (not per and bool(names)))
        self.showValues(self.store.get(self.selected))
        self.fit()

    def mode(self,per):
        self.store.data['per']=per
        self.load()
        self.sync()
        self.persist()

    def showValues(self,p):
        self.loading=True
        self.power.setChecked(bool(p[0]))
        for w,value in zip(self.knobs+self.sliders,p[1:]):w.setValue(value)
        self.loading=False
        self.display(p)

    def display(self,p):
        self.power.setText('●  On' if p[0] else 'Off')
        for i,title in enumerate(['Bass','Treble']):
            self.values[i].setText(f'{title}   {p[i+1]}%')
        for v,x,s in zip(self.readouts,p[3:],self.sliders):
            v.setText(f'{x/2:g}')
            s.setToolTip(f'{s.accessibleName()}   {x/2:+g} dB')
        self.preset.setCurrentIndex(next((i for i,v in enumerate(self.presets.values(),1) if p[1:]==v[1:]),0))

    def edit(self,*_):
        if self.loading:return
        p=[int(self.power.isChecked())]+[round(w.value()) for w in self.knobs+self.sliders]
        self.display(p)
        self.store.change(self.selected,p)
        self.sync()
        self.saveTimer.start()

    def sync(self):
        try:self.store.sync(self.outputs)
        except OSError as err:self.scope.setText('Could not apply settings: '+str(err))

    def persist(self):
        try:self.store.save()
        except OSError as err:self.scope.setText('Could not save settings: '+str(err))

    def applyPreset(self,i):
        if i:
            p=self.presets[self.preset.itemText(i)].copy()
            p[0]=int(self.power.isChecked())
            self.showValues(p)
            self.edit()

    def savePreset(self):
        title,ok=QInputDialog.getText(self,'Save preset','Preset name')
        title=title.strip()
        if not ok or not title:return
        if title in self.presets or title=='Custom':
            QMessageBox.information(self,'STAVA FX','Choose a different name.')
            return
        self.presets[title]=self.store.data['presets'][title]=self.store.get(self.selected)
        self.preset.addItem(title)
        self.preset.setCurrentText(title)
        self.persist()

    def connectDevice(self):
        guid=self.selected
        name,key,*_=self.outputs[guid]
        action='Detach' if key else 'Attach'
        if QMessageBox.question(self,'STAVA FX',f'{action} STAVA FX · {name}?\nWindows audio will restart once.')!=QMessageBox.StandardButton.Yes:return
        script=Path(__file__).with_name('output.ps1')
        args=f'-NoProfile -ExecutionPolicy RemoteSigned -File "{script}" -Endpoint {guid.strip("{}")} -Action {action}'
        ret=ctypes.windll.shell32.ShellExecuteW(None,'runas','powershell.exe',args,None,0)
        if ret<=32:QMessageBox.warning(self,'STAVA FX','Could not start device setup.')
        else:QTimer.singleShot(8000,self.checkSetup)

    def checkSetup(self):
        self.refresh(True)

    def toggleEq(self):
        self.eq.setVisible(self.eq.isHidden())
        self.expand.setText('Equalizer   ▾' if self.eq.isHidden() else 'Equalizer   ▴')
        self.fit()

    def fit(self):
        self.setFixedWidth(374 if self.eq.isHidden() else 558)
        self.layout().activate()
        self.setFixedHeight(self.layout().sizeHint().height())
        if self.anchor is not None:
            screen=QApplication.screenAt(self.anchor) or QApplication.primaryScreen()
            r=screen.availableGeometry().adjusted(10,10,-10,-10)
            x=max(r.left(),min(r.right()-self.width(),self.anchor.x()-self.width()//2))
            y=r.top() if self.anchor.y()<r.center().y() else r.bottom()-self.height()
            self.move(x,max(r.top(),y))

    def popup(self):
        self.anchor=QCursor.pos()
        self.refresh()
        self.fit()
        self.show()
        self.raise_()
        self.activateWindow()

    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton and event.position().y()<55:
            self.anchor=None
            self.windowHandle().startSystemMove()
        else:super().mousePressEvent(event)

    def keyPressEvent(self,event):
        if event.key()==Qt.Key.Key_Escape:self.hide()
        else:super().keyPressEvent(event)

def main():
    app=QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setStyle('Fusion')
    app.setStyleSheet(STYLE)
    app.setWindowIcon(icon())
    socket=QLocalSocket()
    socket.connectToServer('StavaFxTrayV1')
    if socket.waitForConnected(250):
        socket.disconnectFromServer()
        return
    server=QLocalServer()
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    if not server.listen('StavaFxTrayV1'):return
    panel=Panel(Store())
    def activate():
        s=server.nextPendingConnection()
        if s:s.deleteLater()
        panel.popup()
    server.newConnection.connect(activate)
    tray=QSystemTrayIcon(icon(),app)
    tray.setToolTip('STAVA FX  ·  Bass & Treble')
    menu=QMenu()
    menu.addAction('Open STAVA FX',panel.popup)
    menu.addAction('Equalizer',lambda: (panel.popup(),panel.eq.isHidden() and panel.toggleEq()))
    menu.addSeparator()
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Run') as run:
        login=menu.addAction('Start at sign-in')
        login.setCheckable(True)
        try:
            winreg.QueryValueEx(run,'STAVA FX')
            login.setChecked(True)
        except FileNotFoundError:pass
    def autostart(checked):
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Run') as run:
            if checked:
                winreg.SetValueEx(run,'STAVA FX',0,winreg.REG_SZ,f'"{sys.executable}" "{Path(__file__).resolve()}" --background')
            else:
                try:winreg.DeleteValue(run,'STAVA FX')
                except FileNotFoundError:pass
    login.toggled.connect(autostart)
    menu.addAction('Quit tray',app.quit)
    tray.setContextMenu(menu)
    def clicked(reason):
        if reason==QSystemTrayIcon.ActivationReason.Trigger:
            if panel.isVisible():panel.hide()
            else:panel.popup()
    tray.activated.connect(clicked)
    tray.show()
    app.aboutToQuit.connect(panel.persist)
    app.aboutToQuit.connect(tray.hide)
    if '--background' not in sys.argv:panel.popup()
    app.exec()

if __name__=='__main__':
    main()
