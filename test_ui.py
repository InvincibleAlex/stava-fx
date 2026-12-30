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

