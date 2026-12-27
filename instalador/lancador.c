/* "Karaoke MIDI.exe": abre o programa com o Python que vem junto. */
#include <windows.h>
#include <wchar.h>

int WINAPI wWinMain(HINSTANCE a, HINSTANCE b, PWSTR args, int mostrar) {
    static wchar_t pasta[MAX_PATH * 4], cmd[32768];
    DWORD n = GetModuleFileNameW(NULL, pasta, MAX_PATH * 4);
    while (n && pasta[n - 1] != L'\\') n--;
    pasta[n] = 0;
    if (_snwprintf(cmd, 32767, L"\"%lspython\\pythonw.exe\" -I -X utf8 \"%lsapp\\abrir.pyw\" %ls", pasta, pasta, args) < 0)
        return 1;
    STARTUPINFOW si = {sizeof si};
    PROCESS_INFORMATION pi;
    if (!CreateProcessW(NULL, cmd, NULL, NULL, FALSE, 0, NULL, pasta, &si, &pi)) {
        MessageBoxW(NULL, L"O programa est\u00e1 incompleto. Instale o Karaok\u00ea MIDI novamente.", L"Karaok\u00ea MIDI", MB_ICONERROR);
        return 1;
    }
    AllowSetForegroundWindow(pi.dwProcessId);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return 0;
}
