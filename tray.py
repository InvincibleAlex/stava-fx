import sys
from functools import cache

from pathlib import Path
from PyQt6.QtCore import Qt, QTimer, QRectF, QPoint
from PyQt6.QtGui import QIcon, QPainter, QColor, QPixmap, QPen, QCursor
from PyQt6.QtWidgets import (QApplication,QWidget,QLabel,QHBoxLayout,QVBoxLayout,
    QPushButton,QSlider,QMenu,QSystemTrayIcon,QComboBox,QInputDialog,QMessageBox,
    QFrame,QStyle)
from PyQt6.QtNetwork import QLocalServer,QLocalSocket
from controls import DEFAULT, FLAT, PRIMARY, Store, devices
from knobs import KnobGraphic
from routing import Router
from sessions import NAMES
from PyQt6.QtWidgets import QFileIconProvider
from PyQt6.QtCore import QFileInfo, QSize
from PyQt6.QtSvg import QSvgRenderer

STYLE="""
QWidget{background:#121419;color:#eef1f7;font:14px 'Segoe UI';}
QFrame#panel{border:1px solid #393d46;border-radius:17px}
QLabel{background:transparent}
QToolTip{background:#242a34;color:#edf4ff;border:1px solid #495568;padding:4px 7px;}
QPushButton#symbol{padding:0px;}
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

@cache
def glyphIcon(asset):
    svg=(Path(__file__).parent/'icons'/(asset+'.svg')).read_bytes()
    glyph=QIcon()
    for state,color in [(QIcon.State.Off,b'#d4dae5'),(QIcon.State.On,b'#9cd5ff')]:
        renderer=QSvgRenderer(svg.replace(b'currentColor',color))
        for size in (20,25,30,40,60):
            pix=QPixmap(size,size)
            pix.fill(Qt.GlobalColor.transparent)
            painter=QPainter(pix)
            renderer.render(painter)
            painter.end()
            glyph.addPixmap(pix,QIcon.Mode.Normal,state)
    return glyph

def setSymbol(b,title,asset,hint=''):
    b.setIcon(glyphIcon(asset))
    b.setAccessibleName(title)
    b.setAccessibleDescription(hint)
    b.setToolTip(title+'\n'+hint if hint else title)

def symbol(title,asset,callback,*,hint='',checkable=True):
    b=button('',callback,checkable)
    b.setObjectName('symbol')
    b.setFixedHeight(36)
    if not checkable:b.setFixedWidth(42)
    b.setIconSize(QSize(20,20))
    setSymbol(b,title,asset,hint)
    return b

class GainSlider(QSlider):
    # One stored unit is 0.5 dB. Ignore the system's lines-per-scroll setting.
    def __init__(self):
        super().__init__(Qt.Orientation.Vertical)
        self._wheel_delta=0

    def wheelEvent(self,event):
        delta=event.angleDelta().y()
        if event.phase()==Qt.ScrollPhase.ScrollBegin or delta*self._wheel_delta<0:
            self._wheel_delta=0
        self._wheel_delta+=delta
        steps=int(self._wheel_delta/120)
        if steps:
            self._wheel_delta-=steps*120
            self.setValue(self.value()+steps)
        event.accept()


class Panel(QFrame):
    def __init__(self,store):
        super().__init__(None,Qt.WindowType.Tool|Qt.WindowType.FramelessWindowHint|Qt.WindowType.WindowStaysOnTopHint)
        self.setObjectName('panel')
        self.setWindowTitle('STAVA FX')
        self.store=store
        self.rules=store.data.setdefault('apps',{})
        self.appPresets=store.data.setdefault('appPresets',{})
        initialize=store.initialize_app_default()
        self.router=Router()
        self.appsMode=False
        self.appKey=None
        self.menuState=None
        self.iconProvider=QFileIconProvider()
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
        for i,(title,asset) in enumerate([('Global','globe'),('Per device','headphones'),('Apps','layout-grid')]):
            b=symbol(title,asset,lambda _,i=i:self.mode(i))
            modes.addWidget(b,1)
            self.modes.append(b)
        self.output=QComboBox()
        self.output.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.output.activated.connect(self.choose)
        body.addWidget(self.output)
        self.appBar=QWidget()
        appLine=QHBoxLayout(self.appBar)
        appLine.setContentsMargins(0,0,0,0)
        self.appBox=QComboBox()
        self.appBox.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.appBox.activated.connect(self.chooseApp)
        self.appBox.setPlaceholderText('Start playback in an app')
        self.appBox.setMaxVisibleItems(12)
        appLine.addWidget(self.appBox,1)
        self.inherit=symbol('Use default','rotate-ccw',self.resetApp,checkable=False,
                            hint='Remove the app override and follow Global or Per device.')
        appLine.addWidget(self.inherit)
        body.addWidget(self.appBar)
        self.appBar.hide()
        self.scope=label('','muted')
        self.scope.setWordWrap(True)
        body.addWidget(self.scope)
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
        self.saveAs=symbol('Save as…','file-pen-line',self.savePreset,checkable=False)
        controls.addWidget(self.saveAs)
        self.presets={'STAVA Original':DEFAULT,'Flat':FLAT,**store.data['presets']}
        self.preset.addItems(['Custom',*self.presets])
        self.expand=symbol('Equalizer','sliders-vertical',self.toggleEq)
        self.expand.setFixedWidth(42)
        controls.addWidget(self.expand)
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
            slider=GainSlider()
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
        if initialize:self.persist()
        self.poll=QTimer(self,interval=2000)
        self.poll.timeout.connect(self.refresh)
        self.poll.start()
        self.monitor=QTimer(self,interval=280)
        self.monitor.timeout.connect(self.pollApps)
        self.monitor.start()

    def pollApps(self):
        visible=self.appsMode and self.isVisible()
        try:self.router.poll(self.outputs,self.rules,visible)
        except (OSError,ValueError,AttributeError) as err:
            if visible:self.scope.setText(str(err))
            return
        if visible:self.refreshApps()

    def refreshApps(self):
        if self.appBox.view().isVisible():return
        apps=self.router.snapshot.get(self.selected,{})
        rows=[]
        for key in (set(apps)|set(self.rules))-{'?'}:
            item=apps.get(key)
            name=item.name if item else NAMES.get(key,Path(key).stem)
            active=bool(item and item.active)
            rows.append((not active,name,key,item.exe if item else ''))
        rows.sort()
        if self.menuState==rows:
            self.appInfo()
            return
        self.menuState=rows
        self.appBox.clear()
        for idle,name,key,exe in rows:
            text=name+('  ·  Idle' if idle else '')
            self.appBox.addItem(text,key)
            i=self.appBox.count()-1
            if exe:self.appBox.setItemIcon(i,self.iconProvider.icon(QFileInfo(exe)))
            self.appBox.setItemData(i,key,Qt.ItemDataRole.ToolTipRole)
        if self.appKey not in (set(apps)|set(self.rules)):
            self.appKey=rows[0][2] if rows else None
        self.appBox.setCurrentIndex(self.appBox.findData(self.appKey) if self.appKey else -1)
        self.load()

    def chooseApp(self,i):
        self.appKey=self.appBox.itemData(i)
        self.load()

    def resetApp(self):
        self.rules.pop(self.appKey,None)
        self.appPresets.pop(self.appKey,None)
        self.router.publish(self.rules)
        self.persist()
        self.menuState=None
        self.refreshApps()

    def appInfo(self):
        custom=self.appKey in self.rules
        self.inherit.setEnabled(custom)
        if not self.appKey:msg='Play audio to see apps on this output'
        elif not custom:
            base=self.defaultTitle() or ('Per device' if self.store.data['per'] else 'Global')
            msg=f'Using {base}  ·  Edit to override'
        else:
            state=self.router.status.get((self.selected,self.appKey),'Waiting for audio')
            msg=state+'  ·  App profile on all outputs'
        self.scope.setText(msg)
        self.scope.setToolTip('App settings replace base effects. Keep STAVA FX running in the tray.')

    def defaultTitle(self):
        name=self.store.data.get('appDefault')
        if name in self.presets and self.presets[name][1:]==self.store.get(self.selected)[1:]:
            return name
        return None

    def appName(self):
        item=self.router.snapshot.get(self.selected,{}).get(self.appKey)
        return item.name if item else NAMES.get(self.appKey,Path(self.appKey).stem)

    def profile(self):
        if self.appsMode and self.appKey in self.rules:return self.rules[self.appKey].copy()
        return self.store.get(self.selected)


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
            self.output.addItem(text if status=='Connected' else '○  '+text,guid)
            self.output.setItemData(self.output.count()-1,f'{name} · {label_} · {status}',Qt.ItemDataRole.ToolTipRole)
        self.output.setCurrentIndex(self.output.findData(self.selected))
        if self.appsMode:self.updateApps()
        self.load()
        self.sync()

    def choose(self,i):
        self.selected=self.output.itemData(i)
        if self.appsMode:self.updateApps()
        self.load()

    def load(self):
        per=self.store.data['per']
        for i,b in enumerate(self.modes):b.setChecked(i==(2 if self.appsMode else per))
        name,key,status,rate,_=self.outputs.get(self.selected,('',None,'No active output',0,''))
        names=[v[0] for v in self.outputs.values() if v[2]=='Connected']
        info=('Only this output' if per else f'All connected outputs ({len(names)})')
        if status!='Connected':info=status
        self.output.setToolTip(name+'  ·  '+status)
        if not per and names and status!='Connected':info+=f'  ·  Global ({len(names)})'
        if self.selected==self.current and status=='Connected':info+='   ·   Default output'
        self.scope.setText(info+('   ·   '+str(rate/1000).rstrip('0').rstrip('.')+' kHz' if rate else ''))
        self.scope.setToolTip(name if per else '\n'.join(names))
        self.updateSaveButton()
        if self.appsMode:self.appInfo()
        for widget in [*self.knobs,self.eq,self.power,self.preset,self.saveAs]:
            widget.setEnabled(bool(self.appKey) if self.appsMode else status=='Connected' or (not per and bool(names)))
        self.showValues(self.profile())
        self.fit()

    def updateApps(self):
        self.menuState=None
        self.pollApps()
        self.refreshApps()

    def mode(self,per):
        self.appsMode=per==2
        self.appBar.setVisible(self.appsMode)
        if self.appsMode:
            self.updateApps()
            return
        self.store.data['per']=bool(per)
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
        preferred=self.appPresets.get(self.appKey) if self.appsMode else None
        for title in (preferred,self.defaultTitle()):
            if title in self.presets and self.presets[title][1:]==p[1:]:
                self.preset.setCurrentText(title)
                return
        self.preset.setCurrentIndex(next((i for i,v in enumerate(self.presets.values(),1) if p[1:]==v[1:]),0))

    def edit(self,*_):
        if self.loading:return
        p=[int(self.power.isChecked())]+[round(w.value()) for w in self.knobs+self.sliders]
        self.display(p)
        if self.appsMode:
            if not self.appKey:return
            self.rules[self.appKey]=p
            self.router.publish(self.rules)
            self.appInfo()
        else:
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
            title=self.preset.itemText(i)
            if self.appsMode and self.appKey:self.appPresets[self.appKey]=title
            p=self.presets[title].copy()
            p[0]=int(self.power.isChecked())
            self.showValues(p)
            self.edit()

    def updateSaveButton(self):
        if self.appsMode:
            hint='Save a numbered preset for this app.'
            if self.appKey:
                title=self.store.next_app_title(self.appName())
                hint=f'Save current settings as “{title}”.'
            setSymbol(self.saveAs,'Save','save',hint)
        else:
            setSymbol(self.saveAs,'Save as…','file-pen-line','Choose a name for a new preset.')

    def savePreset(self):
        if self.appsMode:
            if not self.appKey:return
            title=self.store.next_app_title(self.appName())
            self.appPresets[self.appKey]=title
            self.rules[self.appKey]=self.profile()
            self.appInfo()
        else:
            title,ok=QInputDialog.getText(self,'Save preset','Preset name')
            title=title.strip()
            if not ok or not title:return
            if title.casefold() in {t.casefold() for t in ['Custom',*self.presets]}:
                QMessageBox.information(self,'STAVA FX','Choose a different name.')
                return
        self.presets[title]=self.store.data['presets'][title]=self.profile()
        if self.store.initialize_app_default():self.sync()
        self.preset.addItem(title)
        self.preset.setCurrentText(title)
        self.updateSaveButton()
        self.persist()

    def toggleEq(self):
        self.eq.setVisible(self.eq.isHidden())
        self.expand.setChecked(not self.eq.isHidden())
        self.fit()

    def fit(self):
        width=374 if self.eq.isHidden() else 558
        self.layout().activate()
        height=self.layout().totalHeightForWidth(width)
        self.setFixedSize(width,max(self.layout().sizeHint().height(),height))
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
    if '--self-test' in sys.argv:
        from routing import matcher
        from controls import DIR
        assert matcher() and not glyphIcon('save').isNull()
        devices()
        return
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
                winreg.SetValueEx(run,'STAVA FX',0,winreg.REG_SZ,(f'"{sys.executable}" --background' if getattr(sys,'frozen',False) else f'"{sys.executable}" "{Path(__file__).resolve()}" --background'))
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
    app.aboutToQuit.connect(panel.router.close)
    app.aboutToQuit.connect(panel.persist)
    app.aboutToQuit.connect(tray.hide)
    if '--background' not in sys.argv:panel.popup()
    app.exec()

if __name__=='__main__':
    main()
