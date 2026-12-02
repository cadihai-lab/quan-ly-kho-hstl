<#
Phục hồi từ một thư mục sao lưu do sao_luu.ps1 (hoặc sao_luu.sh, không mã hóa) tạo ra. Tương đương phuc_hoi.sh.
CHƯA KIỂM THỬ TRÊN WINDOWS (viết ngày 02/12/2026); chạy thử theo docs/HUONG_DAN_VAN_HANH.md trước khi dùng thật.

Cách dùng (PowerShell):
  .\scripts\phuc_hoi.ps1 -Nguon D:\sao_luu\20261202-224500 -CsdlDich kho_hstl_phuc_hoi [-MediaDich C:\kho-hstl-phuc-hoi]

- Kiểm tra mã băm trước.
- Tạo CSDL MỚI, không ghi đè CSDL đang chạy. CSDL đích đã có thì dừng.
- Phục hồi xong thì kiểm tra chuỗi băm nhật ký trên CSDL mới.
- Cần tài khoản có quyền tạo CSDL: PG_ADMIN_USER (mặc định postgres), mật khẩu trong PG_ADMIN_PASSWORD
  hoặc tệp %APPDATA%\postgresql\pgpass.conf. Không hỏi mật khẩu (tránh treo khi chạy tự động).
#>
param(
    [Parameter(Mandatory = $true)][string]$Nguon,
    [Parameter(Mandatory = $true)][string]$CsdlDich,
    [string]$MediaDich = ""
)
$ErrorActionPreference = "Stop"
$DuAn = Split-Path -Parent $PSScriptRoot

function Doc-Env($tep) {
    if (Test-Path $tep) {
        foreach ($dong in Get-Content -Encoding UTF8 $tep) {
            if ($dong -match '^\s*([A-Z_][A-Z0-9_]*)=(.*)$' -and -not [Environment]::GetEnvironmentVariable($Matches[1])) {
                [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2].Trim())
            }
        }
    }
}
function Lay($ten, $macDinh) { $v = [Environment]::GetEnvironmentVariable($ten); if ($v) { $v } else { $macDinh } }
function Chay($exe, $thamSo) {
    & $exe @thamSo
    if ($LASTEXITCODE -ne 0) { throw "$exe trả về mã lỗi $LASTEXITCODE" }
}

Doc-Env (Join-Path $DuAn ".env")
$DbUser = Lay "DB_USER" "kho_hstl_app"; $DbHost = Lay "DB_HOST" "127.0.0.1"; $DbPort = Lay "DB_PORT" "5432"
$Admin = Lay "PG_ADMIN_USER" "postgres"
$PgBin = Lay "PG_BIN" ""
function Exe($ten) { if ($PgBin) { Join-Path $PgBin "$ten.exe" } else { "$ten.exe" } }
$Python = Lay "PYTHON" (Join-Path $DuAn "venv\Scripts\python.exe")

Write-Output "1. Kiểm tra mã băm"
foreach ($dong in Get-Content (Join-Path $Nguon "SHA256SUMS")) {
    $ma, $ten = $dong -split '\s+\*?', 2
    if ($ten -like "*.gpg") { throw "Bản sao lưu đã mã hóa GPG: giải mã trước (bản Windows không hỗ trợ)." }
    $thuc = (Get-FileHash -Algorithm SHA256 (Join-Path $Nguon $ten)).Hash.ToLower()
    if ($thuc -ne $ma) { throw "Sai mã băm: $ten" }
    Write-Output "${ten}: OK"
}
$Dump = Join-Path $Nguon "csdl.dump"
if (-not (Test-Path $Dump)) { throw "Không có csdl.dump" }

Write-Output "2. Tạo CSDL mới $CsdlDich (chủ sở hữu $DbUser)"
$env:PGPASSWORD = Lay "PG_ADMIN_PASSWORD" ""
$tonTai = & (Exe "psql") -w -h $DbHost -p $DbPort -U $Admin -d postgres -Atc "SELECT 1 FROM pg_database WHERE datname='$CsdlDich'"
if ($LASTEXITCODE -ne 0) { throw "Không kết nối được PostgreSQL bằng $Admin. Đặt PG_ADMIN_PASSWORD hoặc pgpass.conf." }
if ("$tonTai".Trim() -eq "1") { throw "CSDL $CsdlDich đã tồn tại. Dừng để tránh ghi đè." }
Chay (Exe "createdb") @("-w", "-h", $DbHost, "-p", $DbPort, "-U", $Admin, "-O", $DbUser, $CsdlDich)
& (Exe "psql") -w -h $DbHost -p $DbPort -U $Admin -d $CsdlDich -qc "CREATE EXTENSION IF NOT EXISTS unaccent; CREATE EXTENSION IF NOT EXISTS pg_trgm;"

Write-Output "3. Phục hồi dữ liệu"
$env:PGPASSWORD = Lay "DB_PASSWORD" ""
Chay (Exe "pg_restore") @("-w", "-h", $DbHost, "-p", $DbPort, "-U", $DbUser, "-d", $CsdlDich, "--no-owner",
                         "--exit-on-error", $Dump)

$TarMedia = Join-Path $Nguon "media.tar.gz"
if ($MediaDich -and (Test-Path $TarMedia)) {
    Write-Output "4. Giải nén media vào $MediaDich"
    New-Item -ItemType Directory -Force -Path $MediaDich | Out-Null
    Chay "tar.exe" @("-C", $MediaDich, "-xzf", $TarMedia)
}

Write-Output "5. Kiểm tra toàn vẹn nhật ký trên CSDL đã phục hồi"
$env:DB_NAME = $CsdlDich
Push-Location $DuAn
try { Chay $Python @("manage.py", "kiem_tra_nhat_ky") } finally { Pop-Location }
Write-Output "Phục hồi xong vào CSDL $CsdlDich. Đổi DB_NAME trong .env khi đã kiểm tra đủ."
