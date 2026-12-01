$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Speech
$root = Split-Path -Parent $PSScriptRoot
$out = Join-Path $root "assets\audio"
New-Item -ItemType Directory -Force -Path $out | Out-Null
$lines = @(
  @{ File = "presenter-01.wav"; Text = "The trap isn't old code. It's moving code you can't see. X-Ray shows you the whole estate before you move a line." },
  @{ File = "presenter-02.wav"; Text = "We don't ask you to trust the rewrite. We show you the delta. Every field, every cent, every case." },
  @{ File = "presenter-03.wav"; Text = "The model runs inside your perimeter. Your code never leaves the building. Zero egress, verifiable." }
)
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$synth.SelectVoice("Microsoft Zira Desktop")
$synth.Rate = 0
foreach ($line in $lines) {
  $path = Join-Path $out $line.File
  $synth.SetOutputToWaveFile($path)
  $synth.Speak($line.Text)
  $synth.SetOutputToNull()
  Write-Output ("{0} {1}" -f $path, (Get-Item $path).Length)
}
$synth.Dispose()
