# Opens the staged report in Word, fills the Table of Contents, List of Figures and List of Tables, saves the final .docx and exports the PDF.
#   powershell -File report/build/word_finalize.ps1 [-Tmp <folder for Word's own output>]
# Word is driven from a background job: called directly from the console, SaveAs2 hung on this document after the field update.
# Word writes into a temporary folder first and the results are then copied into report\.
#   -NoCopy leaves the results in -Tmp only (for trial builds).
param([string]$Tmp = $env:TEMP, [switch]$NoCopy)
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$src  = Join-Path $root "report\build\_stage2.docx"
$docx = Join-Path $root "report\Capstone_Project_Report_2026-27.docx"
$pdf  = Join-Path $root "report\Capstone_Project_Report_2026-27.pdf"
$tdocx = Join-Path $Tmp "capstone_report_tmp.docx"
$tpdf  = Join-Path $Tmp "capstone_report_tmp.pdf"
foreach ($f in @($tdocx, $tpdf)) { if (Test-Path $f) { Remove-Item $f -Force } }
$job = Start-Job -ArgumentList $src, $tdocx, $tpdf {
  param($src, $tdocx, $tpdf)
  $w = New-Object -ComObject Word.Application
  $w.Visible = $false
  $w.DisplayAlerts = 0
  try {
    $d = $w.Documents.Open($src, $false, $false)
    foreach ($t in $d.TablesOfContents) { $t.Update() }
    $d.Fields.Update() | Out-Null
    foreach ($t in $d.TablesOfContents) { $t.UpdatePageNumbers() }
    $d.SaveAs2($tdocx, 16)
    $d.ExportAsFixedFormat($tpdf, 17)
    "pages: " + $d.ComputeStatistics(2)
    $d.Close($false)
  } finally { $w.Quit() }
}
Wait-Job $job -Timeout 600 | Out-Null
Receive-Job $job
if ($job.State -ne "Completed" -or -not (Test-Path $tpdf)) { throw "Word step did not finish (job state: $($job.State))" }
if ($NoCopy) { "left in $Tmp"; return }
Copy-Item $tdocx $docx -Force
Copy-Item $tpdf $pdf -Force
"copied to report\"
