import tray
from controls import Store, DEFAULT
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory
app=tray.QApplication([])
app.setStyle('Fusion')
app.setStyleSheet(tray.STYLE)
a,b='a','b'
devices={a:('Samsung USB C Earphones',tray.PRIMARY,'Connected',48000,'Headset Earphone'),b:('LG Display','two','Connected',44100,'HDMI')}
with TemporaryDirectory() as tmp, patch('tray.devices',return_value=(a,devices)) as dev,patch('controls.publish') as publish:
    path=Path(tmp)/'profiles.json'
    panel=tray.Panel(Store(path))
    panel.setAttribute(tray.Qt.WidgetAttribute.WA_DontShowOnScreen)
    panel.show()
    app.processEvents()
    panel.grab().save('build/compact.png')
    panel.toggleEq()
    app.processEvents()
    panel.grab().save('build/eq.png')
    from PyQt6.QtCore import QPointF,QPoint,Qt
    from PyQt6.QtGui import QWheelEvent
    def scroll(slider,delta):
        event=QWheelEvent(QPointF(),QPointF(),QPoint(),QPoint(0,delta),
                          Qt.MouseButton.NoButton,Qt.KeyboardModifier.NoModifier,
                          Qt.ScrollPhase.NoScrollPhase,False)
        app.sendEvent(slider,event)
    for i,slider in enumerate(panel.sliders):
        start=slider.value()
        for delta,offset in [(120,1),(-120,0),(60,0),(60,1),(-240,-1),(120,0)]:
            scroll(slider,delta)
            assert slider.value()==start+offset
            assert float(panel.readouts[i].text())==(start+offset)/2
            assert panel.store.get(a)[3+i]==start+offset
        slider.setValue(24)
        scroll(slider,120)
        assert slider.value()==24
        slider.setValue(-24)
        scroll(slider,-120)
        assert slider.value()==-24
        slider.setValue(start)
    print('PASS 0.5 dB per notch, fine scrolling and limits on all 11 sliders')
    panel.knobs[0].setValue(35)
    panel.sliders[1].setValue(-4)
    assert all(panel.store.get(g)[1]==35 for g in [a,b])
    panel.mode(True)
    panel.knobs[0].setValue(60)
    panel.power.click()
    panel.persist()
    assert Store(path).get(a)[:2]==[0,60]
    dev.return_value=(b,{b:devices[b]})
    panel.refresh()
    assert panel.knobs[0].value()==35
    dev.return_value=(a,devices)
    panel.refresh()
    assert panel.knobs[0].value()==60 and not panel.power.isChecked()
    panel.mode(False)
    assert panel.knobs[0].value()==35 and panel.power.isChecked()
    panel.applyPreset(1)
    assert panel.store.get(b)==DEFAULT
    print('PASS tray, global, per device, persistence, reconnection, bypass, presets')

    # New active endpoint joins on the next poll, without a connect action.
    c='c'
    third=('Realtek(R) Audio','three','Connected',48000,'Speakers')
    dev.return_value=(c,{**devices,c:third})
    panel.refresh()
    assert panel.selected==c and panel.store.get(c)==DEFAULT
    publish.assert_any_call('three',DEFAULT)
    panel.mode(True)
    panel.knobs[1].setValue(43)
    dev.return_value=(a,devices)
    panel.refresh()
    dev.return_value=(c,{**devices,c:third})
    panel.refresh()
    assert panel.knobs[1].value()==43 and panel.store.get(b)[2]==10
    print('PASS new automatic device and per-device reconnection')

from controls import fx_key
assert fx_key(None,['other',tray.PRIMARY.lower()])==tray.PRIMARY
assert fx_key(tray.PRIMARY,None)==tray.PRIMARY
assert fx_key('unexpected',[]) is None
print('PASS single and composite EFX detection')
