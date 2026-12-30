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

    from sessions import App
    active={'discord.exe':App('Discord','',True), 'chrome.exe':App('Google Chrome','',True)}
    base=panel.store.get(c)
    with patch('routing.sessions',return_value={c:active}):
        panel.mode(2)
        assert panel.appKey=='discord.exe'
        panel.power.click()
        panel.chooseApp(panel.appBox.findData('chrome.exe'))
        panel.appBox.setCurrentIndex(panel.appBox.findData('chrome.exe'))
        assert panel.power.isChecked()
        panel.knobs[0].setValue(50)
        scroll(panel.sliders[1],120)
        panel.pollApps()
        panel.persist()
        panel.grab().save('build/apps.png')
        panel.toggleEq()
        panel.grab().save('build/apps-compact.png')
        rules=Store(path).data['apps']
        assert rules['chrome.exe'][1]==50 and rules['chrome.exe'][4]==1
        assert rules['discord.exe'][0]==0 and panel.store.get(c)==base
        panel.inherit.click()
        assert panel.profile()==base and 'chrome.exe' not in panel.rules
        panel.mode(True)
        assert panel.store.get(c)==base and panel.store.data['per']
        panel.router.close()
        print('PASS simultaneous app preferences, EQ, bypass, reset, persistence and device isolation')

from controls import fx_key
assert fx_key(None,['other',tray.PRIMARY.lower()])==tray.PRIMARY
assert fx_key(tray.PRIMARY,None)==tray.PRIMARY
assert fx_key('unexpected',[]) is None
print('PASS single and composite EFX detection')


# Test migrating the old base, keeping real overrides and numbering snapshots.
with TemporaryDirectory() as tmp, patch('tray.devices',return_value=(a,devices)), \
        patch('controls.publish') as publish, patch('routing.sessions',return_value={a:active}), \
        patch('tray.QInputDialog.getText') as prompt:
    path=Path(tmp)/'profiles.json'
    store=Store(path)
    main=[1,20,10,0,6,4,2]+[0]*7
    prior=[1,16,*main[2:]]
    store.data.update({'global':prior,'presets':{'Main':main},'apps':{
        'chrome.exe':prior.copy(),'game.exe':[0,*prior[1:]],'music.exe':DEFAULT.copy()}})
    panel=tray.Panel(store)
    panel.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    panel.show()
    app.processEvents()
    assert store.get(a)==store.get(b)==main
    publish.assert_any_call(tray.PRIMARY,main)
    assert 'chrome.exe' not in panel.rules and panel.rules['game.exe']==[0,*main[1:]]
    assert panel.rules['music.exe']==DEFAULT
    for btn,title in zip([*panel.modes,panel.expand],['Global','Per device','Apps','Equalizer']):
        assert not btn.text() and not btn.icon().isNull()
        assert btn.accessibleName()==btn.toolTip()==title
    panel.expand.click()
    assert panel.expand.isChecked() and panel.eq.isVisible()
    panel.expand.click()
    assert not panel.expand.isChecked() and panel.eq.isHidden()
    panel.modes[2].click()
    def choose(key):
        index=panel.appBox.findData(key)
        panel.appBox.setCurrentIndex(index)
        panel.chooseApp(index)
    choose('chrome.exe')
    assert panel.preset.currentText()=='Main'
    def checkAction(btn,title,hint):
        assert not btn.text() and not btn.icon().isNull() and not btn.isCheckable()
        assert btn.accessibleName()==title and btn.toolTip().startswith(title+'\n')
        assert hint in btn.accessibleDescription() and hint in btn.toolTip()
    checkAction(panel.inherit,'Use default','Remove the app override')
    checkAction(panel.saveAs,'Save','Google Chrome 1')
    saveIcon=panel.saveAs.icon().cacheKey()
    assert 'Using Main' in panel.scope.text()
    panel.knobs[0].setValue(35)
    panel.saveAs.click()
    assert panel.preset.currentText()=='Google Chrome 1'
    checkAction(panel.saveAs,'Save','Google Chrome 2')
    panel.sliders[1].setValue(7)
    panel.saveAs.click()
    assert panel.preset.currentText()=='Google Chrome 2'
    choose('discord.exe')
    assert panel.preset.currentText()=='Main'
    panel.knobs[1].setValue(43)
    panel.saveAs.click()
    assert panel.preset.currentText()=='Discord 1'
    panel.router.close()
    panel.close()
    panel=tray.Panel(Store(path))
    panel.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    panel.show()
    panel.mode(2)
    choose('chrome.exe')
    assert panel.preset.currentText()=='Google Chrome 2'
    panel.saveAs.click()
    assert panel.preset.currentText()=='Google Chrome 3'
    presets=Store(path).data['presets']
    assert presets['Main']==main and presets['Google Chrome 1'][4]==6
    assert presets['Google Chrome 2'][4]==7 and presets['Discord 1'][2]==43
    assert not prompt.called
    panel.inherit.click()
    assert panel.profile()==main and panel.preset.currentText()=='Main'
    panel.mode(0)
    checkAction(panel.saveAs,'Save as…','Choose a name')
    assert panel.saveAs.icon().cacheKey()!=saveIcon
    panel.mode(1)
    checkAction(panel.saveAs,'Save as…','Choose a name')
    prompt.return_value=('Preset test',True)
    panel.saveAs.click()
    assert Store(path).data['presets']['Preset test']==main
    panel.mode(0)
    panel.knobs[0].setValue(24)
    panel.persist()
    assert not panel.store.initialize_app_default() and Store(path).get(a)[1]==24
    panel.router.close()
    print('PASS Main default, icon controls, tooltips and independent app numbering across restarts')
