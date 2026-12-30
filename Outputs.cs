using System;
using System.IO;
using System.IO.MemoryMappedFiles;
using System.Collections.Generic;
using System.Linq;
using System.Security.AccessControl;
using System.Security.Principal;
using System.ServiceProcess;
using System.Threading;
using Microsoft.Win32;

// No IPC or commands from the tray. Only active render endpoints under HKLM
// may acquire the fixed, installed audio DLL. Audio parameters are data only.
sealed class Outputs : ServiceBase {
    const string Root = @"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Render";
    const string State = @"SOFTWARE\STAVA FX\AutoOutputs";
    const string Classes = @"SOFTWARE\Classes\CLSID\";
    const string Effects = @"SOFTWARE\Classes\AudioEngine\AudioProcessingObjects\";
    const string Primary = "{8AC5E685-2111-43F8-B79D-0B636381A222}";
    const string Fx = "{d04e05a6-594b-4fb6-a80d-01af5eed7d1d},";
    const string Single = Fx + "7", Multi = Fx + "15";
    const string Modes = "{d3993a3f-99c2-4402-b5ec-a92a0367664b},7";
    const string DefaultMode = "{C18E2F7E-933D-4965-B7D1-1EEF228D2AF3}";
    const string Disabled = "{1da5d803-d492-4edd-8c23-e0c0ffee7f0e},5";
    const string Format = "{f19f064d-082c-4e27-bc73-6882a1bb8e4c},0";
#if TEST
    static readonly string Dir = Path.Combine(Path.GetTempPath(),Guid.NewGuid().ToString());
    static readonly string Sandbox = @"Software\StavaTest-"+Guid.NewGuid().ToString();
    static readonly RegistryKey HK=Registry.CurrentUser.CreateSubKey(Sandbox);
#else
    static readonly string Dir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),"STAVA FX");
    static readonly RegistryKey HK = Registry.LocalMachine;
#endif
    static readonly StringComparer CI = StringComparer.OrdinalIgnoreCase;
    static string Key(Guid g) { return "{8AC5E685"+g.ToString("B").Substring(9).ToUpperInvariant(); }
    static string[] List(RegistryKey k,string name) {
        var value=k.GetValue(name);
        if(value==null) return new string[0];
        if(!(value is string[])) throw new InvalidDataException(name);
        return (string[])value;
    }
    static void Log(string text) {
#if TEST
        Console.WriteLine(text);
#endif
        try {
            string file=Path.Combine(Dir,"outputs.log");
            if(File.Exists(file) && new FileInfo(file).Length>262144) File.Delete(file);
            File.AppendAllText(file,DateTime.Now.ToString("s")+" "+text+Environment.NewLine);
        } catch(IOException){}
    }
    static void Prepare(string id) {
        string dll=Path.Combine(Dir,"StavaTone.dll");
        string profile=Path.Combine(Dir,id+".bin");
        if(IsOurs(id) && !File.Exists(profile)){
            var template=new byte[4096];
            using(var src=new FileStream(Path.Combine(Dir,"global.bin"),FileMode.Open,FileAccess.Read,FileShare.ReadWrite)){
                if(src.Length!=4096 || src.Read(template,0,4096)!=4096)throw new InvalidDataException("Profile size");
            }
            using(var f=new FileStream(profile,FileMode.CreateNew,FileAccess.Write)) f.Write(template,0,template.Length);
            var sid=new SecurityIdentifier(File.ReadAllText(Path.Combine(Dir,"owner.sid")).Trim());
            var acl=File.GetAccessControl(profile);
            acl.AddAccessRule(new FileSystemAccessRule(sid,FileSystemRights.Read|FileSystemRights.Write,AccessControlType.Allow));
            File.SetAccessControl(profile,acl);
        }
        using(var com=HK.CreateSubKey(Classes+id+@"\InprocServer32")){
            var old=com.GetValue(null) as string;
            if(old!=null && !CI.Equals(old,dll))throw new InvalidDataException("Class collision");
            com.SetValue(null,dll);
            com.SetValue("ThreadingModel","Both");
        }
        using(var src=HK.OpenSubKey(Effects+Primary))
        using(var dst=HK.CreateSubKey(Effects+id)){
            foreach(string k in src.GetValueNames())dst.SetValue(k,src.GetValue(k),src.GetValueKind(k));
        }
    }

    static RegistryKey WriteFx(string name) {
        return HK.OpenSubKey(Root+@"\"+name+@"\FxProperties",RegistryKeyPermissionCheck.ReadWriteSubTree,
            RegistryRights.ReadKey|RegistryRights.SetValue);
    }
    static bool IsOurs(string s){return s!=null && s.StartsWith("{8AC5E685-",StringComparison.OrdinalIgnoreCase);}
    static bool Eligible(string name) {
        using(var device=HK.OpenSubKey(Root+@"\"+name)){
            if(device==null || !object.Equals(device.GetValue("DeviceState"),1))return false;
            using(var props=device.OpenSubKey("Properties")){
                if(props==null || object.Equals(props.GetValue(Disabled),1))return false;
                var fmt=props.GetValue(Format) as byte[];
                if(fmt==null || fmt.Length<16)return false;
                int ch=BitConverter.ToUInt16(fmt,10),rate=BitConverter.ToInt32(fmt,12);
                return ch>=1 && ch<=8 && rate>=8000 && rate<=192000;
            }
        }
    }
    const string Streams=@"SOFTWARE\STAVA FX\Streams";
    const string StreamSingle=Fx+"5", StreamMulti=Fx+"13";
    const string StreamModes="{d3993a3f-99c2-4402-b5ec-a92a0367664b},5";
    static string StreamId(string id){return "{8AC5E686"+id.Substring(9);}
    static readonly Dictionary<string,MemoryMappedFile> maps=new Dictionary<string,MemoryMappedFile>(CI);
    static bool serving;
    static void Share(string id){
        if(!serving || maps.ContainsKey(id))return;
        var acl=new MemoryMappedFileSecurity();
        foreach(string sid in new[]{"S-1-5-18","S-1-5-19","S-1-5-20",File.ReadAllText(Path.Combine(Dir,"owner.sid")).Trim()}){
            acl.AddAccessRule(new AccessRule<MemoryMappedFileRights>(new SecurityIdentifier(sid),
                sid=="S-1-5-18"?MemoryMappedFileRights.FullControl:MemoryMappedFileRights.ReadWrite,AccessControlType.Allow));
        }
        maps[id]=MemoryMappedFile.CreateOrOpen(@"Global\StavaFX.Apps."+id,21520,
            MemoryMappedFileAccess.ReadWrite,MemoryMappedFileOptions.None,acl,HandleInheritability.None);
    }
    static bool Attach(Guid endpoint,bool stream,string baseId){
        string name=endpoint.ToString("B"),id=stream?StreamId(baseId):baseId;
        string single=stream?StreamSingle:Single,multi=stream?StreamMulti:Multi,modesKey=stream?StreamModes:Modes;
        if(!Eligible(name) || id==Primary)return false;
        if(stream)Share(baseId);
        using(var check=HK.OpenSubKey(Root+@"\"+name+@"\FxProperties")){
            if(check!=null && (CI.Equals(check.GetValue(single) as string,id) || List(check,multi).Contains(id,CI)))return false;
            if(stream && (check==null || !(CI.Equals(check.GetValue(Single) as string,baseId) || List(check,Multi).Contains(baseId,CI))))return false;
            if(check==null){
                using(var device=HK.OpenSubKey(Root+@"\"+name,true)){
                    if(device==null)return false;
                    using(device.CreateSubKey("FxProperties")){}
                }
            }
        }
        using(var fx=WriteFx(name)){
            if(fx==null || object.Equals(fx.GetValue(Disabled),1))return false;
            string old=(string)fx.GetValue(single);
            var chain=List(fx,multi);
            if(CI.Equals(old,id)||chain.Contains(id,CI))return false;
            if(!stream && (IsOurs(old)||chain.Any(IsOurs)))return false;
            if(old!=null && chain.Length!=0)return false;
            Guid g;
            if(old!=null && (!Guid.TryParse(old,out g)||g==Guid.Empty))return false;
            if(chain.Any(x=>!Guid.TryParse(x,out g)))return false;
            if(fx.GetValue(Fx+"1")!=null || fx.GetValue(Fx+"2")!=null)return false;
            var modes=List(fx,modesKey);
            if(modes.Length!=0 && !modes.Contains(DefaultMode,CI))return false;
            // Keep the OEM chain in its exact order, including multi-string type.
            using(var journal=HK.CreateSubKey((stream?Streams:State)+@"\"+name)){
                journal.SetValue("Class",id);
                journal.SetValue("Single",old??"");
                journal.SetValue("Chain",chain,RegistryValueKind.MultiString);
                journal.SetValue("HadChain",fx.GetValue(multi)!=null?1:0);
                journal.SetValue("HadModes",fx.GetValue(modesKey)!=null?1:0);
                journal.Flush();
                Prepare(id);
                try {
                    if(modes.Length==0)fx.SetValue(modesKey,new[]{DefaultMode},RegistryValueKind.MultiString);
                    if(old!=null || chain.Length!=0 || fx.GetValue(multi)!=null){
                        var before=old!=null?new[]{old}:chain;
                        fx.SetValue(multi,before.Concat(new[]{id}).ToArray(),RegistryValueKind.MultiString);
                        if(old!=null)fx.DeleteValue(single);
                    }else fx.SetValue(single,id);
                }catch{Restore(fx,journal,id,stream);throw;}
                Log("Attached "+(stream?"stream ":"endpoint ")+name+" after "+(chain.Length+(old==null?0:1))+" existing effect(s)");
                return true;
            }
        }
    }
    static void Restore(RegistryKey fx,RegistryKey journal,string id,bool stream){
        string single=stream?StreamSingle:Single,multi=stream?StreamMulti:Multi,modesKey=stream?StreamModes:Modes;
        var old=(string)journal.GetValue("Single","");
        string current=(string)fx.GetValue(single);
        if(CI.Equals(current,id))fx.DeleteValue(single,false);
        var chain=List(fx,multi);
        if(chain.Contains(id,CI)){
            var rest=chain.Where(c=>!CI.Equals(c,id)).ToArray();
            if(old.Length!=0 && rest.Length==1 && CI.Equals(old,rest[0]) && (current==null || CI.Equals(current,old))){
                fx.SetValue(single,old);
                fx.DeleteValue(multi,false);
            }else if(rest.Length==0 && object.Equals(journal.GetValue("HadChain"),0))fx.DeleteValue(multi,false);
            else fx.SetValue(multi,rest,RegistryValueKind.MultiString);
        }
        if(object.Equals(journal.GetValue("HadModes"),0) && (fx.GetValue(single)==null || CI.Equals(fx.GetValue(single) as string,old)) &&
            (fx.GetValue(multi)==null || List(fx,multi).SequenceEqual(List(journal,"Chain"),CI)) &&
            List(fx,modesKey).SequenceEqual(new[]{DefaultMode},CI)) fx.DeleteValue(modesKey,false);
    }
    static void Undo(){Undo(true);Undo(false);}
    static void Undo(bool stream){
        using(var state=HK.OpenSubKey(stream?Streams:State,true)){
            if(state==null)return;
            foreach(string name in state.GetSubKeyNames()){
                Guid g;
                if(!Guid.TryParseExact(name,"B",out g))continue;
                string id=g==Guid.Parse(File.ReadAllText(Path.Combine(Dir,"device.txt")).Trim())?Primary:Key(g);
                if(stream)id=StreamId(id);
                using(var journal=state.OpenSubKey(name))
                using(var fx=WriteFx(name)){
                    if(id==Primary || (string)journal.GetValue("Class")!=id)continue;
                    if(fx!=null)Restore(fx,journal,id,stream);
                }
                using(var cls=HK.OpenSubKey(Classes+id+@"\InprocServer32")){
                    if(cls!=null && !CI.Equals(cls.GetValue(null) as string,Path.Combine(Dir,"StavaTone.dll")))continue;
                }
                HK.DeleteSubKeyTree(Classes+id,false);
                HK.DeleteSubKeyTree(Effects+id,false);
                state.DeleteSubKeyTree(name,false);
                Log("Restored "+name);
            }
        }
    }
    static bool Scan(){
        bool changed=false;
        if(!File.Exists(Path.Combine(Dir,"StavaTone.dll")))return false;
        var primary=Guid.Parse(File.ReadAllText(Path.Combine(Dir,"device.txt")).Trim());
        using(var root=HK.OpenSubKey(Root)){
            foreach(string name in root.GetSubKeyNames()){
                Guid g;
                if(!Guid.TryParseExact(name,"B",out g))continue;
                try{
                    string id=g==primary?Primary:Key(g);
                    if(g!=primary)changed|=Attach(g,false,id);
                    changed|=Attach(g,true,id);
                }
                catch(Exception e){Log(name+" "+e.Message);}
            }
        }
        return changed;
    }
    static void RefreshAudio(){
        using(var sound=new ServiceController("Audiosrv")){
            if(sound.Status!=ServiceControllerStatus.Running)return;
            if(sound.DependentServices.Any(s=>s.Status!=ServiceControllerStatus.Stopped)){
                Log("Refresh deferred: active dependent service");return;
            }
            var timeout=TimeSpan.FromSeconds(15);
            try {
                sound.Stop();
                sound.WaitForStatus(ServiceControllerStatus.Stopped,timeout);
            }finally{
                sound.Refresh();
                if(sound.Status==ServiceControllerStatus.Stopped)sound.Start();
                sound.WaitForStatus(ServiceControllerStatus.Running,timeout);
            }
            Log("Audio refreshed");
        }
    }
    readonly ManualResetEvent stop=new ManualResetEvent(false);
    Thread worker;
    protected override void OnStart(string[] args){
        serving=true;
        foreach(string f in Directory.GetFiles(Dir,"{8AC5E685-*.bin")){
            try{Share(Path.GetFileNameWithoutExtension(f));}catch(Exception e){Log(e.Message);}
        }
        worker=new Thread(delegate(){
            DateTime last=DateTime.MinValue;
            while(!stop.WaitOne(4000)){
                try {
                    if((DateTime.UtcNow-last).TotalSeconds<20)continue;
                    if(Scan()){
                        last=DateTime.UtcNow;
                        RefreshAudio();
                    }
                }catch(Exception e){Log(e.Message);}
            }
        });
        worker.Start();
    }
    protected override void OnStop(){stop.Set();RequestAdditionalTime(35000);worker.Join(33000);}
#if TEST
    static void Check(bool ok,[System.Runtime.CompilerServices.CallerLineNumber] int line=0){if(!ok)throw new Exception("Test failed at "+line);}
    static void Main(){
        Directory.CreateDirectory(Dir);
        try{
            File.WriteAllText(Path.Combine(Dir,"owner.sid"),WindowsIdentity.GetCurrent().User.Value);
            File.WriteAllBytes(Path.Combine(Dir,"global.bin"),new byte[4096]);
            File.WriteAllText(Path.Combine(Dir,"device.txt"),Guid.NewGuid().ToString());
            File.WriteAllBytes(Path.Combine(Dir,"StavaTone.dll"),new byte[0]);
            using(var src=HK.CreateSubKey(Effects+Primary))src.SetValue("MajorVersion",1);
            foreach(int scenario in new[]{0,1,2,3,4,5}){
                Guid device=Guid.NewGuid();
                string path=Root+@"\"+device.ToString("B");
                string[] original=Enumerable.Range(0,3).Select(i=>Guid.NewGuid().ToString("B")).ToArray();
                using(var endpoint=HK.CreateSubKey(path))
                using(var props=endpoint.CreateSubKey("Properties"))
                using(var fx=endpoint.CreateSubKey("FxProperties")){
                    endpoint.SetValue("DeviceState",1);
                    byte[] fmt=new byte[48];fmt[10]=8;fmt[12]=128;fmt[13]=187;
                    props.SetValue(Format,fmt);
                    if(scenario==1){fx.SetValue(Single,original[0]);fx.SetValue(StreamSingle,original[1]);}
                    if(scenario==2)fx.SetValue(StreamMulti,original);
                    if(scenario==2){fx.SetValue(Multi,original);fx.SetValue(Modes,new[]{DefaultMode});}
                    if(scenario==3)fx.SetValue(Disabled,1);
                    if(scenario==4)endpoint.SetValue("DeviceState",8);
                    if(scenario==5)fx.SetValue(Modes,new[]{original[1]});
                    Check(Scan()==(scenario<3));
                    Check(!Scan());
                    if(scenario==2)Check(List(fx,Multi).SequenceEqual(original.Concat(new[]{Key(device)})));
                    if(scenario==1)Check(List(fx,StreamMulti).SequenceEqual(new[]{original[1],StreamId(Key(device))}));
                    if(scenario==2)Check(List(fx,StreamMulti).SequenceEqual(original.Concat(new[]{StreamId(Key(device))})));
                    endpoint.SetValue("DeviceState",8);
                    Check(!Scan());
                    Undo();
                    Check(List(fx,StreamMulti).SequenceEqual(scenario==2?original:new string[0]));
                    Check((string)fx.GetValue(StreamSingle)==(scenario==1?original[1]:null));
                    Check(fx.GetValue(StreamModes)==null);
                    Check(List(fx,Multi).SequenceEqual(scenario==2?original:new string[0]));
                    Check((string)fx.GetValue(Single)==(scenario==1?original[0]:null));
                    Check((fx.GetValue(Modes)!=null)==(scenario==2||scenario==5));
                    Console.WriteLine("PASS scenario "+scenario);
                }
            }
        }finally{
            HK.Dispose();
            Registry.CurrentUser.DeleteSubKeyTree(Sandbox);
            Directory.Delete(Dir,true);
        }
    }
#else
    static void Main(string[] args){
        if(args.Length==1 && args[0]=="--scan"){Scan();return;}
        if(args.Length==1 && args[0]=="--restore"){Undo();return;}
        ServiceBase.Run(new Outputs{ServiceName="StavaFXOutputs"});
    }

#endif
}
