cd C:\Users\shami\Downloads\Capstone\ppt_work
Remove-Item -Recurse -Force img_out -ErrorAction SilentlyContinue
$ppt=New-Object -ComObject PowerPoint.Application
$p=$ppt.Presentations.Open("$PWD\Capstone_Presentation_Does_Architecture_Matter.pptx",$true,$false,$false)
$p.Export("$PWD\img_out","PNG",1200,900)
$p.Close(); $ppt.Quit()
