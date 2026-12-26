# Baut Programm und beide Setup-Dateien. Aufruf: installer\build.ps1 [-Test]
param([switch]$Test)
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot)
function Ok($m){ if($LASTEXITCODE -ne 0){ throw "$m fehlgeschlagen" } }
$app='Lagerverwaltung_HLG\backend\app'
$ver=(Select-String -Path "$app\version.py" -Pattern "'([\d.]+)'").Matches[0].Groups[1].Value
$hinweis=([regex]::Match([IO.File]::ReadAllText("$PWD\$app\version.py"),"HINWEIS = '([^']*)'")).Groups[1].Value
New-Item -ItemType Directory -Force build | Out-Null
python -m pip install -q -r Lagerverwaltung_HLG\backend\requirements.txt pywebview==6.2.1 pyinstaller==6.22.3 pillow; Ok 'pip'
python -c "from PIL import Image,ImageOps; i=Image.open(r'$app\static\logo_hlg.jpg').convert('RGB'); s=max(i.size); q=Image.new('RGB',(s,s),'white'); q.paste(i,((s-i.width)//2,(s-i.height)//2)); q.resize((256,256),Image.LANCZOS).save(r'build\hlg.ico',sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])"; Ok 'Icon'
if(!(Test-Path build\MicrosoftEdgeWebview2Setup.exe)){ Invoke-WebRequest 'https://go.microsoft.com/fwlink/p/?LinkId=2124703' -OutFile build\MicrosoftEdgeWebview2Setup.exe }
if((Get-AuthenticodeSignature build\MicrosoftEdgeWebview2Setup.exe).Status -ne 'Valid'){ throw 'WebView2-Signatur ungueltig' }
# Nur Programmdateien, bewusst kein Bestand und keine Bestandsfotos
New-Item -ItemType Directory -Force build\static | Out-Null
Copy-Item "$app\static\*" build\static -Include *.js,*.css,*.html,logo_hlg.jpg -Force
function App($dist){ python -m PyInstaller --noconfirm --clean --log-level WARN --windowed --name HLG_Lager --icon "$PWD\build\hlg.ico" --paths $app --paths installer --add-data "$PWD\build\static;static" --collect-submodules uvicorn --hidden-import main --hidden-import updater --hidden-import multipart --distpath $dist --workpath build\pyi --specpath build installer\hlg_lager.py; Ok 'PyInstaller' }
$iscc=@("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe","$env:ProgramFiles\Inno Setup 6\ISCC.exe") | Where-Object {Test-Path $_} | Select-Object -First 1
if(!$iscc){ choco install innosetup -y --no-progress; $iscc="${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" }
App 'dist'
& $iscc /Q "/DAppVer=$ver" /DMITBESTAND installer\setup.iss; Ok 'Setup'
& $iscc /Q "/DAppVer=$ver" installer\setup.iss; Ok 'Update'
$h=(Get-FileHash ausgabe\HLG_Lager_Update.exe -Algorithm SHA256).Hash.ToLower()
[IO.File]::WriteAllText("$PWD\ausgabe\version.json",(@{version=$ver;datei="HLG_Lager_Update_$ver.exe";sha256=$h;hinweis=$hinweis}|ConvertTo-Json))
if($Test){
  $orig=[IO.File]::ReadAllText("$PWD\$app\version.py")
  try { [IO.File]::WriteAllText("$PWD\$app\version.py","VERSION = '99.0.0'`n"); App 'dist99' } finally { [IO.File]::WriteAllText("$PWD\$app\version.py",$orig) }
  & $iscc /Q '/DAppVer=99.0.0' '/DDist=..\dist99\HLG_Lager' '/O.\build\test99' installer\setup.iss; Ok 'Testupdate'
}
Get-ChildItem ausgabe | Format-Table Name,Length
