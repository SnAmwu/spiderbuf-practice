Get-CimInstance Win32_Process |
  Where-Object { $_.CommandLine -like '*ios_reverser_opus*' } |
  Select-Object ProcessId, Name, CommandLine | Format-List
