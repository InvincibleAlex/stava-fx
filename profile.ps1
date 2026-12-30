function Initialize-Profile([string]$key) {
    $file=Join-Path $dir "$key.bin"
    if(!(Test-Path $file)){
        [IO.File]::WriteAllBytes($file,[byte[]]::new(4096))
    }
    if((Get-Item $file).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Invalid profile path'}
    $user=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    icacls.exe $file /grant "*${user}:(R,W)" | Out-Null
    if($LASTEXITCODE){throw 'Could not set profile access'}
}
