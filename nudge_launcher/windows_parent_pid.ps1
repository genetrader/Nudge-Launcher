$ErrorActionPreference = "Stop"

Add-Type -ErrorAction SilentlyContinue -TypeDefinition @"
using System;
using System.Runtime.InteropServices;

public static class ParentPidNative {
    [StructLayout(LayoutKind.Sequential)]
    public struct PROCESS_BASIC_INFORMATION {
        public IntPtr Reserved1;
        public IntPtr PebBaseAddress;
        public IntPtr Reserved2_0;
        public IntPtr Reserved2_1;
        public IntPtr UniqueProcessId;
        public IntPtr InheritedFromUniqueProcessId;
    }

    [DllImport("ntdll.dll")]
    public static extern int NtQueryInformationProcess(
        IntPtr processHandle,
        int processInformationClass,
        ref PROCESS_BASIC_INFORMATION processInformation,
        int processInformationLength,
        out int returnLength
    );
}
"@

$info = [ParentPidNative+PROCESS_BASIC_INFORMATION]::new()
$returnLength = 0
$proc = Get-Process -Id $PID -ErrorAction Stop
$status = [ParentPidNative]::NtQueryInformationProcess(
    $proc.Handle,
    0,
    [ref]$info,
    [Runtime.InteropServices.Marshal]::SizeOf($info),
    [ref]$returnLength
)

if ($status -ne 0) {
    exit 1
}

$info.InheritedFromUniqueProcessId.ToInt64()

