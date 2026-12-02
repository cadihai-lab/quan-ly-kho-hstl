<#
Sao lưu CSDL PostgreSQL và thư mục tệp (media) của Kho HSTL trên Windows. Tương đương scripts/sao_luu.sh.
CHƯA KIỂM THỬ TRÊN WINDOWS (viết ngày 02/12/2026); chạy thử theo docs/HUONG_DAN_VAN_HANH.md trước khi dùng thật.

Mỗi lần chạy tạo thư mục <SAO_LUU_DIR>\<yyyyMMdd-HHmmss>\ gồm:
  csdl.dump      bản sao lưu đầy đủ CSDL (pg_dump định dạng custom)
  media.tar.gz   toàn bộ tệp đính kèm, bản quét (tar.exe có sẵn trong Windows 10/11)
  SHA256SUMS     mã băm, cùng định dạng với bản Linux (sha256sum -c đọc được)

Cấu hình đọc từ .env của dự án (DB_*, MEDIA_ROOT) và các biến:
  SAO_LUU_DIR        thư mục lưu bản sao (mặc định <dự án>\sao_luu)
  SAO_LUU_DICH_2     thư mục thứ hai (ổ khác, ổ mạng), để trống nếu chưa có
  SAO_LUU_GIU_NGAY   số ngày giữ bản cũ (mặc định 0 = không tự xóa)
  PG_BIN             thư mục chứa pg_dump.exe nếu chưa có trong PATH, ví dụ C:\Program Files\PostgreSQL\16\bin
Bản Windows không mã hóa GPG: đặt bản sao lưu trên ổ có BitLocker.
Mật khẩu CSDL lấy từ DB_PASSWORD trong .env.
#>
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

Doc-Env (Join-Path $DuAn ".env")
$DbName = Lay "DB_NAME" "kho_hstl"; $DbUser = Lay "DB_USER" "kho_hstl_app"
$DbHost = Lay "DB_HOST" "127.0.0.1"; $DbPort = Lay "DB_PORT" "5432"
$Media = Lay "MEDIA_ROOT" (Join-Path $DuAn "media")
$Goc = Lay "SAO_LUU_DIR" (Join-Path $DuAn "sao_luu")
$Dich2 = Lay "SAO_LUU_DICH_2" ""
$GiuNgay = [int](Lay "SAO_LUU_GIU_NGAY" "0")
$PgBin = Lay "PG_BIN" ""
$PgDump = if ($PgBin) { Join-Path $PgBin "pg_dump.exe" } else { "pg_dump.exe" }
$PgRestore = if ($PgBin) { Join-Path $PgBin "pg_restore.exe" } else { "pg_restore.exe" }
$env:PGPASSWORD = Lay "DB_PASSWORD" ""

$ThoiDiem = Get-Date -Format "yyyyMMdd-HHmmss"
$Dich = Join-Path $Goc $ThoiDiem
New-Item -ItemType Directory -Force -Path $Dich | Out-Null
$NhatKy = Join-Path $Goc "sao_luu.log"
function Ghi($s) { $d = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $s"; Write-Output $d; Add-Content -Encoding UTF8 $NhatKy $d }
function Chay($exe, $thamSo) {
    & $exe @thamSo
    if ($LASTEXITCODE -ne 0) { throw "$exe trả về mã lỗi $LASTEXITCODE" }
}
function Ghi-Ma-Bam($thuMuc) {
    $dong = Get-ChildItem -File $thuMuc | Where-Object Name -ne "SHA256SUMS" | Sort-Object Name | ForEach-Object {
        "$((Get-FileHash -Algorithm SHA256 $_.FullName).Hash.ToLower())  $($_.Name)" }
    [IO.File]::WriteAllLines((Join-Path $thuMuc "SHA256SUMS"), [string[]]$dong)
}
function Kiem-Ma-Bam($thuMuc) {
    foreach ($dong in Get-Content (Join-Path $thuMuc "SHA256SUMS")) {
        $ma, $ten = $dong -split '\s+\*?', 2
        $thuc = (Get-FileHash -Algorithm SHA256 (Join-Path $thuMuc $ten)).Hash.ToLower()
        if ($thuc -ne $ma) { throw "Sai mã băm: $ten" }
    }
}

try {
    Ghi "Bắt đầu sao lưu $ThoiDiem vào $Dich"
    Chay $PgDump @("-w", "-h", $DbHost, "-p", $DbPort, "-U", $DbUser, "-d", $DbName, "-Fc", "-Z", "6",
                   "-f", (Join-Path $Dich "csdl.dump"))
    & $PgRestore -l (Join-Path $Dich "csdl.dump") | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "tệp csdl.dump không đọc được" }

    if (Test-Path $Media) {
        Chay "tar.exe" @("-C", (Split-Path -Parent $Media), "-czf", (Join-Path $Dich "media.tar.gz"),
                         (Split-Path -Leaf $Media))
    } else { Ghi "Chưa có thư mục media ($Media), bỏ qua" }

    Ghi-Ma-Bam $Dich
    Ghi "Đã tạo: $((Get-ChildItem -File $Dich).Name -join ' ')"

    if ($Dich2) {
        New-Item -ItemType Directory -Force -Path $Dich2 | Out-Null
        Copy-Item -Recurse $Dich (Join-Path $Dich2 $ThoiDiem)
        Kiem-Ma-Bam (Join-Path $Dich2 $ThoiDiem)
        Ghi "Đã chép và kiểm tra bản thứ hai tại $(Join-Path $Dich2 $ThoiDiem)"
    } else { Ghi "CẢNH BÁO: chưa cấu hình SAO_LUU_DICH_2, mới có 1 bản sao lưu" }

    if ($GiuNgay -gt 0) {
        Get-ChildItem -Directory $Goc -Filter "20*" | Where-Object LastWriteTime -lt (Get-Date).AddDays(-$GiuNgay) |
            ForEach-Object { Remove-Item -Recurse -Force $_.FullName; Ghi "Đã xóa bản cũ $($_.FullName)" }
    }
    Ghi "Hoàn tất sao lưu $ThoiDiem"
} catch {
    Ghi "LỖI: sao lưu $ThoiDiem thất bại: $_"
    exit 1
}
