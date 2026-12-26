; Erzeugt zwei Dateien:  /DMITBESTAND  = HLG_Lager_setup.exe (mit Excel-Bestand, privat)
;                        ohne          = HLG_Lager_Update.exe (nur Programm, öffentlich)
#ifndef AppVer
  #define AppVer "1.0.0"
#endif
#ifndef Dist
  #define Dist "..\dist\HLG_Lager"
#endif
#define App "..\Lagerverwaltung_HLG\backend\app"
#define Daten "{localappdata}\HLG Lagerverwaltung"
#ifdef MITBESTAND
  #define Ausgabe "HLG_Lager_setup"
#else
  #define Ausgabe "HLG_Lager_Update"
#endif

[Setup]
AppId={{6C1D9B52-8A55-4C0B-9E0B-2B7E7A11F0C4}
AppName=HLG Lagerverwaltung
AppVersion={#AppVer}
AppPublisher=Historische Löschgruppe
DefaultDirName={localappdata}\Programs\HLG Lagerverwaltung
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
DisableDirPage=yes
WizardStyle=modern
SetupIconFile=..\build\hlg.ico
UninstallDisplayIcon={app}\HLG_Lager.exe
OutputDir=..\ausgabe
OutputBaseFilename={#Ausgabe}
Compression=lzma2
SolidCompression=yes
CloseApplications=no

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"

[Tasks]
Name: "desktopicon"; Description: "Symbol auf dem Desktop anlegen"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#Dist}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\build\MicrosoftEdgeWebview2Setup.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall; Check: not HatWebView2
#ifdef MITBESTAND
Source: "{#App}\lager.db"; DestDir: "{#Daten}"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "{#App}\seed_data.json"; DestDir: "{#Daten}"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "{#App}\static\imported_images\*"; DestDir: "{#Daten}\imported_images"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "{#App}\static\category_icons\*"; DestDir: "{#Daten}\category_icons"; Flags: onlyifdoesntexist uninsneveruninstall
#endif

[Icons]
Name: "{autoprograms}\HLG Lagerverwaltung"; Filename: "{app}\HLG_Lager.exe"
Name: "{autodesktop}\HLG Lagerverwaltung"; Filename: "{app}\HLG_Lager.exe"; Tasks: desktopicon

[Run]
Filename: "{tmp}\MicrosoftEdgeWebview2Setup.exe"; Parameters: "/silent /install"; StatusMsg: "Fensterkomponente wird eingerichtet ..."; Check: not HatWebView2; Flags: skipifdoesntexist
Filename: "{app}\HLG_Lager.exe"; Description: "Lagerverwaltung jetzt starten"; Flags: nowait postinstall skipifsilent
Filename: "{app}\HLG_Lager.exe"; Flags: nowait; Check: IstUpdate

[Code]
const
  Laeuft = 'HLG_Lagerverwaltung_laeuft';
var
  Wahl: TInputOptionWizardPage;
  Ordner: TInputDirWizardPage;

function IstUpdate: Boolean;
begin
  Result := ExpandConstant('{param:UPDATE|0}') = '1';
end;

function HatWebView2: Boolean;
var V: String;
begin
  Result := (RegQueryStringValue(HKLM32, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', V)
    or RegQueryStringValue(HKCU, 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', V))
    and (V <> '') and (V <> '0.0.0.0');
end;

function DatenDa: Boolean;
begin
  Result := FileExists(ExpandConstant('{#Daten}\lager.db'));
end;

function AltApp(Pfad: String): String;
var P: String;
begin
  P := RemoveBackslash(Pfad);
  Result := '';
  if P = '' then Exit;
  if FileExists(P + '\lager.db') then Result := P
  else if FileExists(P + '\backend\app\lager.db') then Result := P + '\backend\app'
  else if FileExists(P + '\Lagerverwaltung_HLG\backend\app\lager.db') then Result := P + '\Lagerverwaltung_HLG\backend\app';
end;

function WarteBisBeendet(Sekunden: Integer): Boolean;
var I: Integer;
begin
  for I := 1 to Sekunden * 4 do begin
    if not CheckForMutexes(Laeuft) then begin Result := True; Exit; end;
    Sleep(250);
  end;
  Result := not CheckForMutexes(Laeuft);
end;

function InitializeSetup: Boolean;
begin
  if IstUpdate then WarteBisBeendet(40);
  Result := True;
  while Result and CheckForMutexes(Laeuft) do
    Result := SuppressibleMsgBox('Die Lagerverwaltung ist noch geöffnet. Bitte zuerst schließen und dann auf „Wiederholen“ klicken.', mbError, MB_RETRYCANCEL, IDCANCEL) = IDRETRY;
end;

function InitializeUninstall: Boolean;
begin
  Result := True;
  while Result and CheckForMutexes(Laeuft) do
    Result := SuppressibleMsgBox('Die Lagerverwaltung ist noch geöffnet. Bitte zuerst schließen und dann auf „Wiederholen“ klicken.', mbError, MB_RETRYCANCEL, IDCANCEL) = IDRETRY;
end;

procedure InitializeWizard;
begin
  Wahl := CreateInputOptionPage(wpWelcome, 'Bestand', 'Mit welchem Bestand soll die Lagerverwaltung starten?',
    'Wenn ihr mit der bisherigen Browser-Version schon Einträge geändert habt, wähle „übernehmen“.', True, False);
#ifdef MITBESTAND
  Wahl.Add('Mitgelieferten Excel-Bestand 2026 verwenden');
#else
  Wahl.Add('Mit leerem Bestand beginnen');
#endif
  Wahl.Add('Bestand aus der bisherigen Browser-Version übernehmen');
  Wahl.SelectedValueIndex := 0;
  Ordner := CreateInputDirPage(Wahl.ID, 'Bisherige Version', 'Wo liegt die bisherige Lagerverwaltung?',
    'Bitte die bisherige Version schließen und ihren Ordner „Lagerverwaltung_HLG“ auswählen. Er wird nur gelesen, nicht verändert.', False, '');
  Ordner.Add('');
  if ExpandConstant('{param:ALTBESTAND|}') <> '' then begin
    Wahl.SelectedValueIndex := 1;
    Ordner.Values[0] := ExpandConstant('{param:ALTBESTAND|}');
  end;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
#ifdef MITBESTAND
  // Immer der mitgelieferte Bestand 2026, ohne Nachfrage (Ausnahme: Aufruf mit /ALTBESTAND=Ordner)
  Result := (PageID = Wahl.ID) or (PageID = Ordner.ID);
#else
  Result := ((PageID = Wahl.ID) and DatenDa) or ((PageID = Ordner.ID) and (DatenDa or (Wahl.SelectedValueIndex = 0)));
#endif
end;

function NextButtonClick(PageID: Integer): Boolean;
begin
  Result := True;
  if (PageID = Ordner.ID) and (not ShouldSkipPage(PageID)) and (AltApp(Ordner.Values[0]) = '') then begin
    SuppressibleMsgBox('In diesem Ordner wurde keine Datenbank (lager.db) gefunden. Bitte den Ordner „Lagerverwaltung_HLG“ auswählen.', mbError, MB_OK, IDOK);
    Result := False;
  end;
end;

procedure KopiereOrdner(Von, Nach: String);
var F: TFindRec;
begin
  if not ForceDirectories(Nach) then RaiseException('Ordner kann nicht angelegt werden: ' + Nach);
  if FindFirst(Von + '\*', F) then try
    repeat
      if F.Attributes and FILE_ATTRIBUTE_DIRECTORY = 0 then
        if not CopyFile(Von + '\' + F.Name, Nach + '\' + F.Name, False) then
          RaiseException('Datei kann nicht übernommen werden: ' + F.Name);
    until not FindNext(F);
  finally
    FindClose(F);
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var Von, Nach: String;
begin
  Result := '';
  if DatenDa or (Wahl.SelectedValueIndex = 0) then Exit;
  Von := AltApp(Ordner.Values[0]);
  Nach := ExpandConstant('{#Daten}');
  if Von = '' then begin Result := 'Der bisherige Bestand wurde nicht gefunden.'; Exit; end;
  try
    KopiereOrdner(Von + '\static\uploads', Nach + '\uploads');
    KopiereOrdner(Von + '\static\imported_images', Nach + '\imported_images');
    KopiereOrdner(Von + '\static\category_icons', Nach + '\category_icons');
    if FileExists(Von + '\seed_data.json') then CopyFile(Von + '\seed_data.json', Nach + '\seed_data.json', False);
    if not CopyFile(Von + '\lager.db', Nach + '\lager.db', True) then RaiseException('Die Datenbank kann nicht übernommen werden.');
  except
    Result := GetExceptionMessage;
  end;
end;
