<#
BỘ CÀI / BỘ CẬP NHẬT Kho HSTL cho máy chủ KHÔNG có Internet. Bấm đúp CAI_DAT.bat (tự xin quyền Administrator).
Gói do GitHub Actions đóng sẵn (.github/workflows/dong-goi-ngoai-tuyen.yml). Xem docs/CHUYEN_VE_MANG_NOI_BO.md.

Tự nhận biết:
  - Máy chưa có <DuAn>\.env  -> CÀI MỚI toàn bộ: Python, PostgreSQL (nếu chưa có), mã nguồn, thư viện, CSDL,
    Caddy (HTTPS), tác vụ tự chạy khi bật máy, sao lưu hằng ngày, tường lửa cổng 443.
    Có thư mục dữ liệu (tham số -DuLieu, hoặc thư mục du_lieu\ cạnh tệp này chứa csdl.dump) thì nạp dữ liệu đó;
    không có thì tạo CSDL trống và tài khoản quản trị "quantri" với mật khẩu tạm.
  - Máy đã có .env -> CẬP NHẬT: sao lưu trước, chép mã nguồn mới, cài thư viện, migrate, chạy lại.
    KHÔNG đụng tới CSDL đang có, .env, media (tệp đính kèm), sao_luu. Dữ liệu không mất.

Tham số: -DuAn C:\kho-hstl  -DuLieu <thư mục bản xuất/bản sao lưu>  -ThuMucCaddy C:\caddy
#>
param(
    [string]$DuAn = "C:\kho-hstl",
    [string]$DuLieu = "",
    [string]$ThuMucCaddy = "C:\caddy",
    [switch]$KhongHoi
)
$ErrorActionPreference = "Stop"
$Goi = $PSScriptRoot
# Python in tiếng Việt ra màn hình/ống dẫn: dùng UTF-8, nếu không sẽ lỗi UnicodeEncodeError (bảng mã cp1252)
$env:PYTHONUTF8 = "1"; $env:PYTHONIOENCODING = "utf-8"
$TacVuApp = "KhoHSTL-UngDung"; $TacVuCaddy = "KhoHSTL-Caddy"; $TacVuSaoLuu = "KhoHSTL-SaoLuu"

function Buoc($s) { Write-Host ""; Write-Host "== $s" -ForegroundColor Cyan }
function Chay($exe, $thamSo) {
    & $exe @thamSo
    if ($LASTEXITCODE -ne 0) { throw "$exe trả về mã lỗi $LASTEXITCODE" }
}
function Ngau-Nhien($n) {
    $kt = [char[]]"ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"
    $b = New-Object byte[] $n; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
    -join ($b | ForEach-Object { $kt[$_ % $kt.Length] })
}
function Tim-PgBin {
    $ds = Get-ChildItem -Directory "$env:ProgramFiles\PostgreSQL" -ErrorAction SilentlyContinue |
        Where-Object { Test-Path (Join-Path $_.FullName "bin\psql.exe") } |
        Sort-Object { [int]($_.Name -replace '\D', '') } -Descending
    if ($ds) { return (Join-Path $ds[0].FullName "bin") }
    return ""
}
function Tim-Python {
    foreach ($p in @("C:\Python312\python.exe", "$env:ProgramFiles\Python312\python.exe",
                     "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe")) {
        if (Test-Path $p) { return $p }
    }
    # Python 3.12 đã cài ở chỗ khác: đọc đường dẫn trong registry (bản 64-bit)
    foreach ($k in @("HKLM:\SOFTWARE\Python\PythonCore\3.12\InstallPath", "HKCU:\SOFTWARE\Python\PythonCore\3.12\InstallPath")) {
        $p = (Get-ItemProperty -Path $k -ErrorAction SilentlyContinue).ExecutablePath
        if ($p -and (Test-Path $p)) { return $p }
    }
    return ""
}
function Mac-Dinh($v, $md) { if ($v) { $v } else { $md } }
function Dang-Nhap-Postgres($kv) {
    # $kv: các dòng .env. Biến môi trường PG_ADMIN_PASSWORD (vừa nhập) được ưu tiên; trống thì psql tự dùng pgpass.conf.
    $cuEap = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    $env:PGPASSWORD = Mac-Dinh $env:PG_ADMIN_PASSWORD $kv["PG_ADMIN_PASSWORD"]
    & (Join-Path $PgBin "psql.exe") -w -h (Mac-Dinh $kv["DB_HOST"] "127.0.0.1") -p (Mac-Dinh $kv["DB_PORT"] "5432") `
        -U (Mac-Dinh $kv["PG_ADMIN_USER"] "postgres") -d postgres -Atc "SELECT 1" 2>$null | Out-Null
    $duoc = $LASTEXITCODE -eq 0
    Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue
    $ErrorActionPreference = $cuEap
    return $duoc
}
function Dem-Ho-So($kv, $csdl) {
    $cuEap = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    $env:PGPASSWORD = $kv["DB_PASSWORD"]
    $so = & (Join-Path $PgBin "psql.exe") -w -h (Mac-Dinh $kv["DB_HOST"] "127.0.0.1") -p (Mac-Dinh $kv["DB_PORT"] "5432") `
        -U (Mac-Dinh $kv["DB_USER"] "kho_hstl_app") -d $csdl -Atc "SELECT count(*) FROM ho_so_hoso" 2>$null
    Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue
    $ErrorActionPreference = $cuEap
    return (Mac-Dinh "$so".Trim() "?")
}
function Bo-Cai($mau) { Get-ChildItem -File (Join-Path $Goi "bo_cai") -Filter $mau -ErrorAction SilentlyContinue | Select-Object -First 1 }

$laAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $laAdmin) { throw "Cần chạy bằng quyền Administrator: bấm đúp CAI_DAT.bat." }

Buoc "Kiểm tra gói"
foreach ($dong in Get-Content (Join-Path $Goi "SHA256SUMS")) {
    if (-not $dong.Trim()) { continue }
    $ma, $ten = $dong -split '\s+\*?', 2
    $thuc = (Get-FileHash -Algorithm SHA256 (Join-Path $Goi $ten)).Hash.ToLower()
    if ($thuc -ne $ma) { throw "Sai mã băm: $ten. Chép lại gói." }
}
Write-Host "Gói: $((Get-Content -Encoding UTF8 (Join-Path $Goi 'PHIEN_BAN.txt')) -join ' | ')"

$TepEnv = Join-Path $DuAn ".env"
$CaiMoi = -not (Test-Path $TepEnv)
if ($CaiMoi) { Write-Host "Chưa có $TepEnv -> CÀI MỚI" -ForegroundColor Yellow }
else { Write-Host "Đã có $TepEnv -> CẬP NHẬT (giữ nguyên dữ liệu)" -ForegroundColor Yellow }
if (-not $KhongHoi) { Read-Host "Nhấn Enter để bắt đầu (Ctrl+C để hủy)" | Out-Null }

if (-not $CaiMoi) {
    Buoc "Sao lưu trước khi cập nhật"
    Chay "powershell.exe" @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", (Join-Path $DuAn "scripts\sao_luu.ps1"))
    if (Get-ScheduledTask -TaskName $TacVuApp -ErrorAction SilentlyContinue) {
        Buoc "Dừng ứng dụng"
        Stop-ScheduledTask -TaskName $TacVuApp
        Start-Sleep -Seconds 3
    }
}

# ---------- Python ----------
Buoc "Python 3.12"
$Python = Tim-Python
if (-not $Python) {
    $bc = Bo-Cai "python-3.12*-amd64.exe"
    if (-not $bc) { throw "Chưa có Python 3.12 và gói không có bộ cài Python (thư mục bo_cai)." }
    Write-Host "Cài $($bc.Name) ..."
    $p = Start-Process -Wait -PassThru $bc.FullName -ArgumentList @("/quiet", "InstallAllUsers=1", "TargetDir=C:\Python312",
        "Include_test=0", "Include_launcher=0", "PrependPath=0", "Shortcuts=0")
    if ($p.ExitCode -ne 0) { throw "Cài Python lỗi (mã $($p.ExitCode))" }
    $Python = Tim-Python
    if (-not $Python) { throw "Đã chạy bộ cài nhưng không thấy Python 3.12" }
}
Write-Host "Dùng $Python"

# ---------- PostgreSQL ----------
Buoc "PostgreSQL"
$PgBin = Tim-PgBin
$MatKhauPg = ""
if (-not $PgBin) {
    if (-not $CaiMoi) { throw "Không tìm thấy PostgreSQL trên máy đang chạy." }
    $bc = Bo-Cai "postgresql-17*-windows-x64.exe"
    if (-not $bc) { throw "Chưa có PostgreSQL và gói không có bộ cài PostgreSQL 17 (thư mục bo_cai)." }
    $MatKhauPg = Ngau-Nhien 24
    Write-Host "Cài $($bc.Name) (mất vài phút) ..."
    $p = Start-Process -Wait -PassThru $bc.FullName -ArgumentList @("--mode", "unattended", "--unattendedmodeui", "none",
        "--superpassword", $MatKhauPg, "--serverport", "5432", "--disable-components", "pgAdmin,stackbuilder")
    if ($p.ExitCode -ne 0) { throw "Cài PostgreSQL lỗi (mã $($p.ExitCode))" }
    $PgBin = Tim-PgBin
    if (-not $PgBin) { throw "Đã chạy bộ cài nhưng không thấy PostgreSQL" }
} elseif ($CaiMoi) {
    Write-Host "Máy đã có PostgreSQL tại $PgBin."
    $ss = Read-Host -AsSecureString "Nhập mật khẩu tài khoản postgres của PostgreSQL này"
    $MatKhauPg = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($ss))
}
Write-Host "Dùng $PgBin"

# ---------- Mã nguồn + thư viện ----------
Buoc "Chép mã nguồn vào $DuAn"
$Tam = Join-Path $env:TEMP "kho_hstl_nguon_$PID"
Expand-Archive -Path (Join-Path $Goi "nguon.zip") -DestinationPath $Tam -Force
New-Item -ItemType Directory -Force -Path $DuAn | Out-Null
# /E: không dùng /MIR để không bao giờ xóa gì trong thư mục dự án.
# /XD phải là đường dẫn đầy đủ: chỉ ghi tên thì robocopy bỏ cả thư mục con trùng tên (apps\sao_luu, templates\sao_luu).
$BoQua = "venv", "media", "sao_luu", "staticfiles", ".git" | ForEach-Object { Join-Path $Tam $_ }
& robocopy.exe $Tam $DuAn /E /NFL /NDL /NJH /NJS /NP /XF ".env" /XD $BoQua
if ($LASTEXITCODE -ge 8) { throw "robocopy lỗi (mã $LASTEXITCODE)" }
Remove-Item -Recurse -Force $Tam
Copy-Item (Join-Path $Goi "PHIEN_BAN.txt") (Join-Path $DuAn "PHIEN_BAN.txt") -Force

Buoc "Cài thư viện (không cần mạng)"
$VenvPy = Join-Path $DuAn "venv\Scripts\python.exe"
if (-not (Test-Path $VenvPy)) { Chay $Python @("-m", "venv", (Join-Path $DuAn "venv")) }
Chay $VenvPy @("-m", "pip", "install", "--no-index", "--find-links", (Join-Path $Goi "wheels"),
               "-r", (Join-Path $DuAn "requirements.txt"), "--disable-pip-version-check", "-q")

# ---------- Cài mới: .env, CSDL ----------
$MatKhauQuanTri = ""
if ($CaiMoi) {
    Buoc "Tạo cấu hình $TepEnv"
    $MatKhauDb = Ngau-Nhien 24
    $soNhan = [Environment]::ProcessorCount
    $soTienTrinh = [Math]::Max(1, [Math]::Min(8, $soNhan))
    $ip = @(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -notlike "169.254.*" -and $_.IPAddress -ne "127.0.0.1" } | ForEach-Object IPAddress)
    $tenMay = $env:COMPUTERNAME.ToLower()
    $hosts = @($tenMay, "localhost", "127.0.0.1") + $ip
    $dongEnv = @(
        "DJANGO_SECRET_KEY=$(Ngau-Nhien 60)",
        "DJANGO_DEBUG=0",
        "DJANGO_ALLOWED_HOSTS=$($hosts -join ',')",
        "DB_NAME=kho_hstl", "DB_USER=kho_hstl_app", "DB_PASSWORD=$MatKhauDb", "DB_HOST=127.0.0.1", "DB_PORT=5432",
        "MEDIA_ROOT=$DuAn\media",
        "SO_TIEN_TRINH=$soTienTrinh", "SO_LUONG_LUONG=8",
        "SO_LAN_SAI_TOI_DA=5", "PHUT_KHOA_TAI_KHOAN=15", "PHUT_HET_PHIEN=30",
        "HO_SO_HET_HAN_CONG_THEM_NAM=1", "HUY_HAN_THUC_HIEN_NGAY=15", "HUY_LUU_HO_SO_NAM=20",
        "SAO_LUU_DIR=$DuAn\sao_luu",
        "# Đặt nơi sao lưu thứ hai (ổ khác hoặc ổ mạng), ví dụ SAO_LUU_DICH_2=E:\SaoLuu-KhoHSTL",
        "SAO_LUU_DICH_2=",
        "PG_BIN=$PgBin", "PG_ADMIN_USER=postgres", "PG_ADMIN_PASSWORD=$MatKhauPg"
    )
    [IO.File]::WriteAllLines($TepEnv, [string[]]$dongEnv, (New-Object Text.UTF8Encoding($false)))
    # Chỉ Administrators và SYSTEM đọc được .env (có mật khẩu)
    & icacls.exe $TepEnv /inheritance:r /grant:r "*S-1-5-32-544:(F)" "*S-1-5-18:(F)" | Out-Null

    Buoc "Tạo tài khoản CSDL kho_hstl_app"
    $env:PGPASSWORD = $MatKhauPg
    $psql = Join-Path $PgBin "psql.exe"
    $coRole = & $psql -w -h 127.0.0.1 -U postgres -d postgres -Atc "SELECT 1 FROM pg_roles WHERE rolname='kho_hstl_app'"
    if ($LASTEXITCODE -ne 0) { throw "Không kết nối được PostgreSQL bằng postgres (sai mật khẩu?)" }
    $lenh = if ("$coRole".Trim() -eq "1") { "ALTER" } else { "CREATE" }
    Chay $psql @("-w", "-h", "127.0.0.1", "-U", "postgres", "-d", "postgres", "-v", "ON_ERROR_STOP=1", "-qc",
                 "$lenh ROLE kho_hstl_app LOGIN PASSWORD '$MatKhauDb'")
    $coDb = & $psql -w -h 127.0.0.1 -U postgres -d postgres -Atc "SELECT 1 FROM pg_database WHERE datname='kho_hstl'"
    if ("$coDb".Trim() -eq "1") { throw "Đã có CSDL kho_hstl trên máy này. Dừng để không ghi đè. Đổi tên/xóa nó trước nếu chắc chắn." }

    if (-not $DuLieu -and (Test-Path (Join-Path $Goi "du_lieu\csdl.dump"))) { $DuLieu = Join-Path $Goi "du_lieu" }
    if ($DuLieu) {
        Buoc "Nạp dữ liệu từ $DuLieu"
        Chay "powershell.exe" @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", (Join-Path $DuAn "scripts\phuc_hoi.ps1"),
                                "-Nguon", $DuLieu, "-CsdlDich", "kho_hstl", "-MediaDich", $DuAn)
    } else {
        Buoc "Tạo CSDL trống"
        Chay (Join-Path $PgBin "createdb.exe") @("-w", "-h", "127.0.0.1", "-U", "postgres", "-O", "kho_hstl_app", "kho_hstl")
    }
    Remove-Item Env:PGPASSWORD
}

# ---------- Cập nhật + nạp dữ liệu mới (ví dụ chuyển dữ liệu từ Render về máy đã cài từ trước) ----------
if (-not $CaiMoi) {
    if (-not $DuLieu -and (Test-Path (Join-Path $Goi "du_lieu\csdl.dump"))) {
        Write-Host ""
        Write-Host "Gói có thư mục du_lieu (bản xuất dữ liệu)." -ForegroundColor Yellow
        Write-Host "Nạp nó vào một CSDL MỚI và chuyển ứng dụng sang CSDL mới đó? CSDL đang dùng được GIỮ NGUYÊN (không xóa)."
        if (-not $KhongHoi -and (Read-Host "Gõ NAP rồi Enter để nạp, Enter để bỏ qua") -eq "NAP") { $DuLieu = Join-Path $Goi "du_lieu" }
    }
    if ($DuLieu) {
        # Tạo CSDL mới cần mật khẩu postgres. Máy cài từ trước có thể không ghi mật khẩu này trong .env: thử, sai thì hỏi.
        $kv = @{}
        Get-Content -Encoding UTF8 $TepEnv | Where-Object { $_ -match '^([A-Z_0-9]+)=(.*)$' } |
            ForEach-Object { if ($_ -match '^([A-Z_0-9]+)=(.*)$') { $kv[$Matches[1]] = $Matches[2].Trim() } }
        $dangNhapDuoc = $false
        for ($lan = 0; $lan -lt 4; $lan++) {
            if ($lan -gt 0) {
                if ($KhongHoi) { break }
                $ss = Read-Host -AsSecureString "Nhập mật khẩu tài khoản postgres của PostgreSQL trên máy này (lần $lan/3)"
                $env:PG_ADMIN_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($ss))
            }
            if (Dang-Nhap-Postgres $kv) { $dangNhapDuoc = $true; break }
        }
        if (-not $dangNhapDuoc) {
            if ($KhongHoi) { throw "Không đăng nhập được PostgreSQL bằng tài khoản quản trị." }
            Write-Warning "Không đăng nhập được PostgreSQL: CHƯA nạp dữ liệu. Ứng dụng vẫn chạy với CSDL cũ. Chạy lại CAI_DAT.bat để thử lại."
            $DuLieu = ""
        }
    }
    if ($DuLieu) {
        $moi = "kho_hstl_" + (Get-Date -Format "yyyyMMdd_HHmm")
        Buoc "Nạp dữ liệu từ $DuLieu vào CSDL mới $moi"
        try {
            Chay "powershell.exe" @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", (Join-Path $DuAn "scripts\phuc_hoi.ps1"),
                                    "-Nguon", $DuLieu, "-CsdlDich", $moi, "-MediaDich", $DuAn)
        } catch {
            if ($KhongHoi) { throw }
            Write-Warning "NẠP DỮ LIỆU LỖI: $_. Ứng dụng chạy tiếp với CSDL cũ, dữ liệu cũ không đổi. Chụp màn hình này gửi lại."
            $DuLieu = ""
        }
    }
    if ($DuLieu) {
        $noiDung = Get-Content -Encoding UTF8 $TepEnv
        $cu = (($noiDung | Where-Object { $_ -like "DB_NAME=*" }) -replace '^DB_NAME=', '')
        if (-not $cu) { $cu = "kho_hstl" }
        Copy-Item $TepEnv "$TepEnv.truoc_nap_$(Get-Date -Format 'yyyyMMdd_HHmm')"
        if ($noiDung -match '^DB_NAME=') { $noiDung = $noiDung -replace '^DB_NAME=.*$', "DB_NAME=$moi" }
        else { $noiDung += "DB_NAME=$moi" }
        [IO.File]::WriteAllLines($TepEnv, [string[]]$noiDung, (New-Object Text.UTF8Encoding($false)))
        Write-Host "Ứng dụng chuyển sang CSDL $moi. CSDL cũ $cu vẫn còn: muốn quay lại thì sửa DB_NAME=$cu trong .env." -ForegroundColor Green
        Write-Host "Số hồ sơ: CSDL cũ $(Dem-Ho-So $kv $cu), CSDL mới $(Dem-Ho-So $kv $moi)" -ForegroundColor Green
    }
}

Buoc "Cập nhật cấu trúc CSDL và giao diện"
Push-Location $DuAn
try {
    Chay $VenvPy @("manage.py", "migrate", "--noinput")
    Chay $VenvPy @("manage.py", "collectstatic", "--noinput", "-v", "0")
    if ($CaiMoi -and -not $DuLieu) {
        $MatKhauQuanTri = "Kho-" + (Ngau-Nhien 12)
        $env:KHO_HSTL_MAT_KHAU_QUAN_TRI = $MatKhauQuanTri
        Chay $VenvPy @("manage.py", "tao_quan_tri", "--ten-dang-nhap", "quantri", "--ho-ten", "Quản trị hệ thống",
                       "--ma-don-vi", "4700", "--ten-don-vi", "Agribank Chi nhánh Khánh Hòa")
        Remove-Item Env:KHO_HSTL_MAT_KHAU_QUAN_TRI
    }
    Chay $VenvPy @("manage.py", "check", "--deploy", "--fail-level", "ERROR")
} finally { Pop-Location }

if ($CaiMoi) {
    Buoc "Caddy (HTTPS) tại $ThuMucCaddy"
    New-Item -ItemType Directory -Force -Path $ThuMucCaddy | Out-Null
    Copy-Item (Join-Path $Goi "caddy.exe") (Join-Path $ThuMucCaddy "caddy.exe") -Force
    $soTienTrinh = [int]((Get-Content $TepEnv | Where-Object { $_ -like "SO_TIEN_TRINH=*" }) -replace '\D', '')
    $cong = (0..($soTienTrinh - 1) | ForEach-Object { "127.0.0.1:$(8000 + $_)" }) -join " "
    $tenCaddy = ((Get-Content $TepEnv | Where-Object { $_ -like "DJANGO_ALLOWED_HOSTS=*" }) -replace '^DJANGO_ALLOWED_HOSTS=', '') -split ',' |
        Where-Object { $_ -and $_ -ne "127.0.0.1" }
    $cf = @"
# Tạo bởi CAI_DAT.ps1. Thêm tên/địa chỉ máy chủ vào dòng có dấu { nếu người dùng gõ địa chỉ khác,
# rồi chạy: $ThuMucCaddy\caddy.exe reload --config $ThuMucCaddy\Caddyfile --adapter caddyfile
{
	storage file_system $ThuMucCaddy\du_lieu
	# Chỉ dùng cổng 443 (cổng 80 có thể đang được IIS hoặc phần mềm khác dùng)
	auto_https disable_redirects
	log {
		output file $ThuMucCaddy\nhat_ky\caddy.log
	}
}

$($tenCaddy -join ', ') {
	tls internal
	handle_path /static/* {
		header Cache-Control "no-cache"
		root * $DuAn\staticfiles
		file_server
	}
	handle {
		reverse_proxy $cong {
			lb_policy least_conn
			lb_try_duration 5s
			fail_duration 10s
		}
	}
	request_body {
		max_size 25MB
	}
}
"@
    [IO.File]::WriteAllText((Join-Path $ThuMucCaddy "Caddyfile"), $cf, (New-Object Text.UTF8Encoding($false)))
    Chay (Join-Path $ThuMucCaddy "caddy.exe") @("validate", "--config", (Join-Path $ThuMucCaddy "Caddyfile"), "--adapter", "caddyfile")

    Buoc "Tác vụ tự chạy khi bật máy (tài khoản SYSTEM)"
    $ai = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
    $caiDatTV = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 `
        -RestartInterval (New-TimeSpan -Minutes 1) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    $khiBat = New-ScheduledTaskTrigger -AtStartup
    Register-ScheduledTask -Force -TaskName $TacVuApp -Principal $ai -Settings $caiDatTV -Trigger $khiBat `
        -Action (New-ScheduledTaskAction -Execute $VenvPy -Argument "scripts\chay_ung_dung.py" -WorkingDirectory $DuAn) | Out-Null
    Register-ScheduledTask -Force -TaskName $TacVuCaddy -Principal $ai -Settings $caiDatTV -Trigger $khiBat `
        -Action (New-ScheduledTaskAction -Execute (Join-Path $ThuMucCaddy "caddy.exe") `
                 -Argument "run --config Caddyfile --adapter caddyfile" -WorkingDirectory $ThuMucCaddy) | Out-Null
    $caiDatSL = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Hours 2) -StartWhenAvailable -AllowStartIfOnBatteries
    Register-ScheduledTask -Force -TaskName $TacVuSaoLuu -Principal $ai -Settings $caiDatSL -Trigger (New-ScheduledTaskTrigger -Daily -At "17:30") `
        -Action (New-ScheduledTaskAction -Execute "powershell.exe" `
                 -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$DuAn\scripts\sao_luu.ps1`"" -WorkingDirectory $DuAn) | Out-Null

    Buoc "Tường lửa (mở cổng 443) và không cho máy ngủ"
    if (-not (Get-NetFirewallRule -DisplayName "Kho HSTL HTTPS 443" -ErrorAction SilentlyContinue)) {
        New-NetFirewallRule -DisplayName "Kho HSTL HTTPS 443" -Direction Inbound -Protocol TCP -LocalPort 443 -Action Allow | Out-Null
    }
    & powercfg.exe /change standby-timeout-ac 0
    Start-ScheduledTask -TaskName $TacVuCaddy
}

Buoc "Chạy ứng dụng"
if (Get-ScheduledTask -TaskName $TacVuApp -ErrorAction SilentlyContinue) { Start-ScheduledTask -TaskName $TacVuApp }
$ok = $false
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 3
    $ma = & curl.exe -sk -o NUL -w "%{http_code}" "https://localhost/tai-khoan/dang-nhap/"
    if ($ma -eq "200") { $ok = $true; break }
}
if ($ok) { Write-Host "Trang đăng nhập trả lời bình thường (https://localhost)." -ForegroundColor Green }
else { Write-Warning "Chưa mở được https://localhost sau 90 giây. Xem tác vụ $TacVuApp và $TacVuCaddy trong Task Scheduler." }

if ($CaiMoi) {
    $goc = Join-Path $ThuMucCaddy "du_lieu\pki\authorities\local\root.crt"
    for ($i = 0; $i -lt 10 -and -not (Test-Path $goc); $i++) { Start-Sleep -Seconds 2 }
    if (Test-Path $goc) { Copy-Item $goc (Join-Path $DuAn "CHUNG_CHI_GOC_cai_vao_may_tram.crt") -Force }
    $tom = @(
        "KHO HSTL - CÀI ĐẶT XONG $(Get-Date -Format 'dd/MM/yyyy HH:mm')",
        "Địa chỉ truy cập: $(($tenCaddy | ForEach-Object { "https://$_" }) -join '  ')",
        "Chứng chỉ gốc cho máy trạm: $DuAn\CHUNG_CHI_GOC_cai_vao_may_tram.crt (cài vào 'Trusted Root Certification Authorities')",
        "Mật khẩu postgres và CSDL: trong $TepEnv (chỉ Administrator đọc được)",
        "Sao lưu: hằng ngày 17:30 vào $DuAn\sao_luu. ĐẶT SAO_LUU_DICH_2 trong .env sang ổ khác."
    )
    if ($MatKhauQuanTri) { $tom += "Tài khoản quản trị: quantri / $MatKhauQuanTri (bắt buộc đổi ở lần đăng nhập đầu)" }
    $tepTom = Join-Path $DuAn "KET_QUA_CAI_DAT.txt"
    [IO.File]::WriteAllLines($tepTom, [string[]]$tom, (New-Object Text.UTF8Encoding($true)))
    & icacls.exe $tepTom /inheritance:r /grant:r "*S-1-5-32-544:(F)" "*S-1-5-18:(F)" | Out-Null
    Write-Host ""; $tom | ForEach-Object { Write-Host $_ -ForegroundColor Green }
} else {
    Write-Host ""; Write-Host "CẬP NHẬT XONG. Phiên bản: $((Get-Content -Encoding UTF8 (Join-Path $DuAn 'PHIEN_BAN.txt')) -join ' | ')" -ForegroundColor Green
}
