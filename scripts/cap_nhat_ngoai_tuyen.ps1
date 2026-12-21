<#
Cài mới hoặc cập nhật Kho HSTL trên máy chủ KHÔNG có Internet, từ gói do GitHub Actions đóng sẵn
(.github/workflows/dong-goi-ngoai-tuyen.yml). Xem docs/CHUYEN_VE_MANG_NOI_BO.md.
CHƯA chạy thử trên máy Windows thật: chỉ chạy thử trên máy Windows của GitHub Actions (cài mới, không có CSDL).

Cách dùng (PowerShell, mở tại thư mục gói đã chép từ USB và giải nén):
  powershell -ExecutionPolicy Bypass -File .\cap_nhat_ngoai_tuyen.ps1 [-DuAn C:\kho-hstl] [-Python <python.exe>]

Các bước:
  1. Kiểm tra mã băm của gói (SHA256SUMS).
  2. Đã có .env (máy đang chạy): sao lưu CSDL và tệp bằng scripts\sao_luu.ps1 trước khi đổi gì.
  3. Dừng tác vụ KhoHSTL-UngDung (nếu có).
  4. Chép mã nguồn mới vào thư mục dự án. Không đụng tới .env, venv, media, sao_luu.
  5. Tạo venv nếu chưa có; cài thư viện từ thư mục wheels (không cần mạng).
  6. Đã có .env: migrate, collectstatic, rồi chạy lại tác vụ KhoHSTL-UngDung.
     Chưa có .env (cài mới): dừng ở đây, làm tiếp theo hướng dẫn rồi chạy lại kịch bản này.
#>
param(
    [string]$DuAn = "C:\kho-hstl",
    [string]$Python = "",
    [string]$TacVu = "KhoHSTL-UngDung"
)
$ErrorActionPreference = "Stop"
$Goi = $PSScriptRoot

function Chay($exe, $thamSo) {
    & $exe @thamSo
    if ($LASTEXITCODE -ne 0) { throw "$exe trả về mã lỗi $LASTEXITCODE" }
}

Write-Output "1. Kiểm tra mã băm của gói"
foreach ($dong in Get-Content (Join-Path $Goi "SHA256SUMS")) {
    if (-not $dong.Trim()) { continue }
    $ma, $ten = $dong -split '\s+\*?', 2
    $thuc = (Get-FileHash -Algorithm SHA256 (Join-Path $Goi $ten)).Hash.ToLower()
    if ($thuc -ne $ma) { throw "Sai mã băm: $ten. Chép lại gói từ USB." }
}
Write-Output "   Gói: $((Get-Content (Join-Path $Goi 'PHIEN_BAN.txt')) -join ' | ')"

$Env = Join-Path $DuAn ".env"
$DangChay = Test-Path $Env
$CoTacVu = [bool](Get-ScheduledTask -TaskName $TacVu -ErrorAction SilentlyContinue)

if ($DangChay) {
    Write-Output "2. Sao lưu trước khi cập nhật"
    Chay "powershell.exe" @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", (Join-Path $DuAn "scripts\sao_luu.ps1"))
} else { Write-Output "2. Chưa có $Env (cài mới): bỏ qua sao lưu" }

if ($CoTacVu) {
    Write-Output "3. Dừng tác vụ $TacVu"
    Stop-ScheduledTask -TaskName $TacVu
    Start-Sleep -Seconds 3
}

Write-Output "4. Chép mã nguồn mới vào $DuAn"
$Tam = Join-Path $env:TEMP "kho_hstl_nguon_$PID"
Expand-Archive -Path (Join-Path $Goi "nguon.zip") -DestinationPath $Tam -Force
New-Item -ItemType Directory -Force -Path $DuAn | Out-Null
# /E: chép cả thư mục con; không dùng /MIR để không bao giờ xóa gì trong thư mục dự án.
& robocopy.exe $Tam $DuAn /E /NFL /NDL /NJH /NJS /NP /XF ".env" /XD "venv" "media" "sao_luu" "staticfiles" ".git"
if ($LASTEXITCODE -ge 8) { throw "robocopy lỗi (mã $LASTEXITCODE)" }
Remove-Item -Recurse -Force $Tam
Copy-Item (Join-Path $Goi "PHIEN_BAN.txt") (Join-Path $DuAn "PHIEN_BAN.txt") -Force

Write-Output "5. Cài thư viện (không cần mạng)"
$VenvPy = Join-Path $DuAn "venv\Scripts\python.exe"
if (-not (Test-Path $VenvPy)) {
    if (-not $Python) {
        $Python = @("$env:LOCALAPPDATA\Programs\Python\Python312\python.exe", "$env:ProgramFiles\Python312\python.exe") |
            Where-Object { Test-Path $_ } | Select-Object -First 1
    }
    if (-not $Python) { throw "Không tìm thấy Python 3.12 (bản x64). Cài từ bộ cài trong gói hoặc chỉ ra bằng -Python." }
    Chay $Python @("-m", "venv", (Join-Path $DuAn "venv"))
}
Chay $VenvPy @("-m", "pip", "install", "--no-index", "--find-links", (Join-Path $Goi "wheels"),
               "-r", (Join-Path $DuAn "requirements.txt"), "--disable-pip-version-check", "-q")

if (-not $DangChay) {
    Write-Output "Đã chép mã nguồn và cài thư viện. Tạo $Env theo docs\CHUYEN_VE_MANG_NOI_BO.md, rồi chạy lại kịch bản này."
    exit 0
}

Write-Output "6. Cập nhật CSDL và giao diện"
Push-Location $DuAn
try {
    Chay $VenvPy @("manage.py", "migrate", "--noinput")
    Chay $VenvPy @("manage.py", "collectstatic", "--noinput", "-v", "0")
    Chay $VenvPy @("manage.py", "check", "--deploy", "--fail-level", "ERROR")
} finally { Pop-Location }

if ($CoTacVu) {
    Start-ScheduledTask -TaskName $TacVu
    Write-Output "Đã chạy lại tác vụ $TacVu"
} else { Write-Output "Chưa có tác vụ ${TacVu}: tạo theo hướng dẫn mục 1.3 bước 7." }
Write-Output "CẬP NHẬT XONG"
