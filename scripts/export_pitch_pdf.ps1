# Open the final pitch in Microsoft PowerPoint, report what PowerPoint itself reads back (slides, transitions, animations, notes),
# export the PDF backup and optionally per-slide PNGs for visual inspection.
#   powershell -File scripts\export_pitch_pdf.ps1 [-PngDir <folder>]
param([string]$PngDir = "")
$root = Split-Path -Parent $PSScriptRoot
$pptx = Join-Path $root "deliverables\HeatWise_AI_Final_10_Slide_Pitch.pptx"
$pdf = Join-Path $root "deliverables\HeatWise_AI_Final_10_Slide_Pitch.pdf"
$effects = @{ 10 = "Fade"; 22 = "Wipe"; 1 = "Appear"; 31 = "Grow/Shrink (emphasis)"; 6 = "?" }
$ppt = New-Object -ComObject PowerPoint.Application
try {
  $p = $ppt.Presentations.Open($pptx, $true, $false, $false)     # read-only, untitled, no window
  "Slides: $($p.Slides.Count)  | size $($p.PageSetup.SlideWidth) x $($p.PageSetup.SlideHeight) pt"
  $totalEffects = 0
  foreach ($s in $p.Slides) {
    $seq = $s.TimeLine.MainSequence
    $types = @{}
    for ($i = 1; $i -le $seq.Count; $i++) { $e = $seq.Item($i); $k = "$($e.EffectType)"; $types[$k] = 1 + [int]$types[$k] }
    $totalEffects += $seq.Count
    $notes = $s.NotesPage.Shapes.Placeholders(2).TextFrame.TextRange.Text.Length
    "Slide {0,2}: transition EntryEffect={1} (3849 = fade smoothly) | animations={2} [{3}] | notes chars={4} | shapes={5}" -f `
      $s.SlideIndex, $s.SlideShowTransition.EntryEffect, $seq.Count, (($types.GetEnumerator() | ForEach-Object { "type $($_.Key) x$($_.Value)" }) -join ", "), $notes, $s.Shapes.Count
  }
  "Total animation effects: $totalEffects"
  $p.SaveAs($pdf, 32)
  if ($PngDir) {
    New-Item -ItemType Directory -Force $PngDir | Out-Null
    foreach ($s in $p.Slides) { $s.Export((Join-Path $PngDir ("s{0:00}.png" -f $s.SlideIndex)), "PNG", 1600, 900) }
  }
  $p.Close()
  "PDF written: $pdf ($((Get-Item $pdf).Length) bytes)"
} finally { $ppt.Quit() }
