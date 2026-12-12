# Print the real working directory of the shell running in a Herdr pane (Windows).
# Herdr tracks the cwd of the pane's top process (the msys2-fish.cmd cmd.exe), which never changes,
# so read the cwd of the deepest fish.exe under that process instead.
param([Parameter(Mandatory)][string]$PaneId)
$ErrorActionPreference = 'Stop'

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class ProcCwd {
  [DllImport("kernel32.dll")] static extern IntPtr OpenProcess(uint a, bool i, int pid);
  [DllImport("kernel32.dll")] static extern bool ReadProcessMemory(IntPtr h, IntPtr addr, byte[] buf, int size, out IntPtr read);
  [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
  [DllImport("ntdll.dll")] static extern int NtQueryInformationProcess(IntPtr h, int cls, byte[] info, int len, out int ret);
  public static string Get(int pid) {
    IntPtr h = OpenProcess(0x0410, false, pid); // QUERY_INFORMATION | VM_READ
    if (h == IntPtr.Zero) return null;
    try {
      byte[] pbi = new byte[48]; int ret;
      if (NtQueryInformationProcess(h, 0, pbi, pbi.Length, out ret) != 0) return null;
      IntPtr peb = (IntPtr)BitConverter.ToInt64(pbi, 8);
      byte[] b8 = new byte[8]; IntPtr rd;
      if (!ReadProcessMemory(h, IntPtr.Add(peb, 0x20), b8, 8, out rd)) return null;   // PEB.ProcessParameters
      IntPtr pp = (IntPtr)BitConverter.ToInt64(b8, 0);
      byte[] us = new byte[16];
      if (!ReadProcessMemory(h, IntPtr.Add(pp, 0x38), us, 16, out rd)) return null;   // CurrentDirectory.DosPath
      int len = BitConverter.ToUInt16(us, 0);
      IntPtr buf = (IntPtr)BitConverter.ToInt64(us, 8);
      byte[] s = new byte[len];
      if (!ReadProcessMemory(h, buf, s, len, out rd)) return null;
      return System.Text.Encoding.Unicode.GetString(s);
    } finally { CloseHandle(h); }
  }
}
'@

$info = & herdr pane process-info --pane $PaneId | ConvertFrom-Json
$shellPid = [int]$info.result.process_info.shell_pid
$procs = Get-CimInstance Win32_Process
$best = $null; $bestDepth = -1
function Walk([int]$id, [int]$depth) {
  foreach ($c in $procs | Where-Object { $_.ParentProcessId -eq $id }) {
    if ($c.Name -eq 'fish.exe' -and $depth -gt $script:bestDepth) { $script:best = $c.ProcessId; $script:bestDepth = $depth }
    Walk $c.ProcessId ($depth + 1)
  }
}
Walk $shellPid 1
if ($best) { $cwd = [ProcCwd]::Get($best); if ($cwd) { $cwd.TrimEnd('\') + '\'; exit 0 } }
exit 1
