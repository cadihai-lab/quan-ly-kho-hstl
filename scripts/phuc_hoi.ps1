<#
Phục hồi từ một thư mục sao lưu do sao_luu.ps1 (hoặc sao_luu.sh, không mã hóa) tạo ra. Tương đương phuc_hoi.sh.
Đã chạy thử trên Windows 11 (PowerShell 5.1, PostgreSQL 16) ngày 02/12/2026.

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
    [string]$MediaDich = "",
    [switch]$DungSql  # bắt buộc nạp từ csdl.sql (dùng khi thử)
)
$ErrorActionPreference = "Stop"
$DuAn = Split-Path -Parent $PSScriptRoot
$env:PYTHONUTF8 = "1"; $env:PYTHONIOENCODING = "utf-8"  # Python in tiếng Việt qua ống dẫn không lỗi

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
function Tim-PgBin($daDat) {
    # Bộ cài EDB không thêm PostgreSQL vào PATH: tự tìm C:\Program Files\PostgreSQL\<phiên bản>\bin
    if ($daDat) { return $daDat }
    if (Get-Command "pg_dump.exe" -ErrorAction SilentlyContinue) { return "" }
    $ds = Get-ChildItem -Directory "$env:ProgramFiles\PostgreSQL" -ErrorAction SilentlyContinue |
        Where-Object { Test-Path (Join-Path $_.FullName "bin\pg_dump.exe") } |
        Sort-Object { [int]($_.Name -replace '\D', '') } -Descending
    if ($ds) { return (Join-Path $ds[0].FullName "bin") }
    throw "Không tìm thấy pg_dump.exe. Đặt PG_BIN là thư mục bin của PostgreSQL."
}
function Chay($exe, $thamSo) {
    & $exe @thamSo
    if ($LASTEXITCODE -ne 0) { throw "$exe trả về mã lỗi $LASTEXITCODE" }
}

Doc-Env (Join-Path $DuAn ".env")
$DbUser = Lay "DB_USER" "kho_hstl_app"; $DbHost = Lay "DB_HOST" "127.0.0.1"; $DbPort = Lay "DB_PORT" "5432"
$Admin = Lay "PG_ADMIN_USER" "postgres"
$PgBin = Tim-PgBin (Lay "PG_BIN" "")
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
# Bản xuất từ Supabase làm bằng pg_dump 17. PostgreSQL cũ hơn (ví dụ 16) không đọc được csdl.dump: khi đó dùng
# csdl.sql (bản dạng văn bản đi kèm, do .github/workflows/xuat-du-lieu-ve-noi-bo.yml tạo) và nạp bằng psql.
$ErrorActionPreference = "Continue"  # Windows PowerShell coi dòng báo lỗi của pg_restore là lỗi dừng nếu để "Stop"
$DsDayDu = & (Exe "pg_restore") -l $Dump 2>$null
$docDuoc = $LASTEXITCODE -eq 0
$ErrorActionPreference = "Stop"
if (-not $docDuoc) { $DungSql = $true }
if ($DungSql) { $DsDayDu = @() }
$Sql = Join-Path $Nguon "csdl.sql"
if ($DungSql) {
    if (-not (Test-Path $Sql)) { throw "pg_restore không đọc được csdl.dump (bản PostgreSQL mới hơn?) và không có csdl.sql" }
    if ($docDuoc) { Write-Output "   Nạp từ csdl.sql (theo yêu cầu -DungSql)" }
    else { Write-Output "   pg_restore máy này không đọc được csdl.dump (bản PostgreSQL mới hơn): dùng csdl.sql" }
}

Write-Output "2. Tạo CSDL mới $CsdlDich (chủ sở hữu $DbUser)"
$env:PGPASSWORD = Lay "PG_ADMIN_PASSWORD" ""
$tonTai = & (Exe "psql") -w -h $DbHost -p $DbPort -U $Admin -d postgres -Atc "SELECT 1 FROM pg_database WHERE datname='$CsdlDich'"
if ($LASTEXITCODE -ne 0) { throw "Không kết nối được PostgreSQL bằng $Admin. Đặt PG_ADMIN_PASSWORD hoặc pgpass.conf." }
if ("$tonTai".Trim() -eq "1") { throw "CSDL $CsdlDich đã tồn tại. Dừng để tránh ghi đè." }
Chay (Exe "createdb") @("-w", "-h", $DbHost, "-p", $DbPort, "-U", $Admin, "-O", $DbUser, $CsdlDich)

# Phần mở rộng (extension) trong bản sao lưu: tài khoản quản trị tạo trước, rồi loại khỏi danh sách phục hồi,
# vì tài khoản ứng dụng không phải chủ của extension (lỗi "must be owner of extension" khi phục hồi).
foreach ($dong in $DsDayDu) {
    if ($dong -match '^\d+; \d+ \d+ EXTENSION - (\S+)') {
        Write-Output "   Tạo extension $($Matches[1])"
        Chay (Exe "psql") @("-w", "-h", $DbHost, "-p", $DbPort, "-U", $Admin, "-d", $CsdlDich, "-v", "ON_ERROR_STOP=1",
                           "-qc", "CREATE EXTENSION IF NOT EXISTS `"$($Matches[1])`"")
    }
}
$DsPhucHoi = Join-Path $env:TEMP "kho_hstl_ds_phuc_hoi_$PID.txt"
# Bản sao lưu từ Supabase (.github/workflows/sao-luu-supabase.yml, pg_dump -n public) có lệnh CREATE SCHEMA public:
# CSDL mới đã có sẵn schema public nên bỏ dòng đó (và lời chú thích của nó), nếu không sẽ lỗi "already exists".
$DsDayDu | Where-Object { $_ -notmatch '^\d+; \d+ \d+ (EXTENSION|COMMENT - EXTENSION|SCHEMA - public|COMMENT - SCHEMA public) ' } |
    Set-Content -Encoding ascii $DsPhucHoi  # pg_restore -L chỉ dùng số thứ tự đầu dòng

Write-Output "3. Phục hồi dữ liệu"
$env:PGPASSWORD = Lay "DB_PASSWORD" ""
if ($DungSql) {
    # Bỏ các dòng mà PostgreSQL cũ không hiểu hoặc trùng với CSDL mới: SET transaction_timeout (có từ bản 17),
    # \restrict / \unrestrict (psql mới), CREATE SCHEMA public và chú thích của nó (CSDL mới đã có schema public).
    $SqlLoc = Join-Path $env:TEMP "kho_hstl_phuc_hoi_$PID.sql"
    $dongSql = Get-Content -Encoding UTF8 $Sql | Where-Object {
        $_ -notmatch '^SET transaction_timeout' -and $_ -notmatch '^\\(un)?restrict ' -and
        $_ -notmatch '^CREATE SCHEMA public;' -and $_ -notmatch '^COMMENT ON SCHEMA public ' }
    [IO.File]::WriteAllLines($SqlLoc, [string[]]$dongSql, (New-Object Text.UTF8Encoding($false)))  # không BOM
    try {
        Chay (Exe "psql") @("-w", "-h", $DbHost, "-p", $DbPort, "-U", $DbUser, "-d", $CsdlDich, "-q",
                           "-v", "ON_ERROR_STOP=1", "--single-transaction", "-f", $SqlLoc)
    } finally { Remove-Item -ErrorAction SilentlyContinue $SqlLoc, $DsPhucHoi }
} else {
try {
    Chay (Exe "pg_restore") @("-w", "-h", $DbHost, "-p", $DbPort, "-U", $DbUser, "-d", $CsdlDich, "--no-owner",
                             "--exit-on-error", "-L", $DsPhucHoi, $Dump)
} finally { Remove-Item -ErrorAction SilentlyContinue $DsPhucHoi }
}

$TarMedia = Join-Path $Nguon "media.tar.gz"
if ($MediaDich -and (Test-Path $TarMedia)) {
    # Tệp nén chứa thư mục media: giải nén vào X tạo ra X\media\...
    Write-Output "4. Giải nén media vào $MediaDich"
    New-Item -ItemType Directory -Force -Path $MediaDich | Out-Null
    Chay "tar.exe" @("-C", $MediaDich, "-xzf", $TarMedia)
}

Write-Output "5. Kiểm tra toàn vẹn nhật ký trên CSDL đã phục hồi"
$env:DB_NAME = $CsdlDich
Push-Location $DuAn
try { Chay $Python @("manage.py", "kiem_tra_nhat_ky") } finally { Pop-Location }
Write-Output "Phục hồi xong vào CSDL $CsdlDich. Đổi DB_NAME trong .env khi đã kiểm tra đủ."
