<#
Triển khai Kho HSTL lên Google Cloud: Cloud Run (ứng dụng) + Cloud SQL PostgreSQL 17 (CSDL) + Cloud Storage (tệp đính
kèm) + Firebase Hosting (địa chỉ https://<project>.web.app, giao diện tĩnh). Xem docs/TRIEN_KHAI_FIREBASE.md.

Chạy trong PowerShell tại thư mục mã nguồn (C:\kho-hstl), sau khi đã cài Google Cloud CLI và chạy `gcloud auth login`.

  .\deploy\google\trien_khai.ps1 -DuAn <project-id> -Buoc HaTang        # lần đầu: tạo CSDL, kho tệp, khóa bí mật
  .\deploy\google\trien_khai.ps1 -DuAn <project-id> -Buoc UngDung       # build + chạy ứng dụng + Firebase Hosting
  .\deploy\google\trien_khai.ps1 -DuAn <project-id> -Buoc ChuyenDuLieu -BanSao C:\kho-hstl\sao_luu\<ngày-giờ>
  .\deploy\google\trien_khai.ps1 -DuAn <project-id> -Buoc CapNhat       # các lần sau: phiên bản mới + migrate

Các bước chạy lại được: thứ gì đã có thì bỏ qua. ChuyenDuLieu chỉ nạp vào CSDL còn trống.
#>
param(
    [Parameter(Mandatory = $true)][string]$DuAn,
    [Parameter(Mandatory = $true)][ValidateSet("HaTang", "UngDung", "ChuyenDuLieu", "CapNhat")][string]$Buoc,
    [string]$BanSao = "",
    [string]$Vung = "asia-southeast1",
    [string]$TenMienRieng = "",
    [string]$MangNoiBo = "",
    [string]$SoProxyTinCay = "0",
    [switch]$KhongMigrate
)
$ErrorActionPreference = "Stop"
$DuAnGoc = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path

$SQL = "kho-hstl-csdl"
$CSDL = "kho_hstl"
$NguoiCSDL = "kho_hstl_app"
$KhoTep = "$DuAn-kho-hstl-tep"
$KhoChuyen = "$DuAn-kho-hstl-chuyen"
$DichVu = "kho-hstl"
$JobLenh = "kho-hstl-lenh"
$JobPhucHoi = "kho-hstl-phuc-hoi"
$TaiKhoanChay = "kho-hstl-run@$DuAn.iam.gserviceaccount.com"
$KetNoi = "${DuAn}:${Vung}:$SQL"

function Ghi($s) { Write-Host "== $s" -ForegroundColor Cyan }
function G {
    # Gọi gcloud, dừng nếu lỗi
    & gcloud @args --project $DuAn
    if ($LASTEXITCODE -ne 0) { throw "Lệnh gcloud lỗi: gcloud $($args -join ' ')" }
}
function GThu {
    # Gọi gcloud để kiểm tra có/không, không dừng khi lỗi (Windows PowerShell 5.1: 2>$null với
    # ErrorActionPreference=Stop sẽ ném lỗi, nên tạm đặt Continue)
    $cu = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    try { & gcloud @args --project $DuAn 2>$null | Out-Null; return ($LASTEXITCODE -eq 0) }
    finally { $ErrorActionPreference = $cu }
}
function NgauNhien([int]$soByte) {
    $b = New-Object byte[] $soByte
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
    return ([Convert]::ToBase64String($b)).Replace("+", "-").Replace("/", "_").TrimEnd("=")
}
function TaoBiMat([string]$ten, [string]$giaTri) {
    if (GThu secrets describe $ten) { Write-Host "   Đã có khóa bí mật $ten"; return }
    $tam = [IO.Path]::GetTempFileName()
    try {
        [IO.File]::WriteAllText($tam, $giaTri)   # không có xuống dòng cuối
        G secrets create $ten --replication-policy=automatic "--data-file=$tam"
    } finally { Remove-Item $tam -Force }
}
function DocBiMat([string]$ten) {
    $v = & gcloud secrets versions access latest --secret=$ten --project $DuAn
    if ($LASTEXITCODE -ne 0) { throw "Không đọc được khóa bí mật $ten" }
    return ($v -join "")
}
function TepBienMoiTruong {
    # Ghi biến môi trường ra tệp YAML (--env-vars-file): tránh lỗi dấu phẩy, dấu ^ khi gcloud.cmd nhận tham số.
    $hosts = @("$DuAn.web.app", "$DuAn.firebaseapp.com", ".run.app")
    $origins = @("https://$DuAn.web.app", "https://$DuAn.firebaseapp.com")
    if ($TenMienRieng) { $hosts += $TenMienRieng; $origins += "https://$TenMienRieng" }
    $bien = [ordered]@{
        DJANGO_DEBUG = "0"
        DJANGO_ALLOWED_HOSTS = ($hosts -join ",")
        CSRF_TRUSTED_ORIGINS = ($origins -join ",")
        DB_NAME = $CSDL; DB_USER = $NguoiCSDL; DB_HOST = "/cloudsql/$KetNoi"; DB_PORT = "5432"
        GS_BUCKET_NAME = $KhoTep
        SESSION_COOKIE_NAME = "__session"; CSRF_USE_SESSIONS = "1"
        SO_PROXY_TIN_CAY = $SoProxyTinCay
        MANG_NOI_BO = $MangNoiBo
        TRO_LY_MO_HINH_GIONG = "/app/giong/vosk-model-vn-0.4"
    }
    $tep = Join-Path $env:TEMP "kho-hstl-bien.yaml"
    $dong = foreach ($k in $bien.Keys) { "${k}: `"$($bien[$k])`"" }
    [IO.File]::WriteAllLines($tep, [string[]]$dong)
    return $tep
}
$BiMat = "DJANGO_SECRET_KEY=kho-hstl-secret-key:latest,DB_PASSWORD=kho-hstl-db-password:latest"

function HaTang {
    Ghi "1. Bật các dịch vụ Google Cloud cần dùng"
    G services enable run.googleapis.com sqladmin.googleapis.com cloudbuild.googleapis.com `
        artifactregistry.googleapis.com secretmanager.googleapis.com storage.googleapis.com firebasehosting.googleapis.com

    Ghi "2. Khóa bí mật (khóa Django, mật khẩu CSDL) trong Secret Manager"
    TaoBiMat "kho-hstl-secret-key" (NgauNhien 48)
    TaoBiMat "kho-hstl-db-password" (NgauNhien 24)

    Ghi "3. Cloud SQL PostgreSQL 17 (gói nhỏ nhất db-f1-micro, sao lưu tự động 17:00 giờ VN, giữ 7 bản)"
    if (GThu sql instances describe $SQL) { Write-Host "   Đã có $SQL" } else {
        $mkGoc = NgauNhien 24
        G sql instances create $SQL --database-version=POSTGRES_17 --edition=ENTERPRISE --tier=db-f1-micro `
            --region=$Vung --storage-type=SSD --storage-size=10 --storage-auto-increase `
            --backup-start-time=10:00 --retained-backups-count=7 "--root-password=$mkGoc"
    }
    if (GThu sql databases describe $CSDL --instance=$SQL) { Write-Host "   Đã có CSDL $CSDL" } else {
        G sql databases create $CSDL --instance=$SQL
    }
    $mk = DocBiMat "kho-hstl-db-password"
    if (GThu sql users describe $NguoiCSDL --instance=$SQL) {
        G sql users set-password $NguoiCSDL --instance=$SQL "--password=$mk"
    } else {
        G sql users create $NguoiCSDL --instance=$SQL "--password=$mk"
    }
    # Tài khoản tạo bằng gcloud thuộc nhóm cloudsqlsuperuser (chủ CSDL), nên tạo được bảng, schema, trigger.

    Ghi "4. Kho tệp Cloud Storage (riêng tư) cho tệp đính kèm, và kho tạm để chuyển dữ liệu"
    foreach ($k in @($KhoTep, $KhoChuyen)) {
        if (GThu storage buckets describe "gs://$k") { Write-Host "   Đã có gs://$k" } else {
            G storage buckets create "gs://$k" --location=$Vung --uniform-bucket-level-access --public-access-prevention
        }
    }

    Ghi "5. Tài khoản dịch vụ chạy ứng dụng và quyền tối thiểu"
    if (GThu iam service-accounts describe $TaiKhoanChay) { Write-Host "   Đã có $TaiKhoanChay" } else {
        G iam service-accounts create kho-hstl-run --display-name="Kho HSTL Cloud Run"
    }
    G projects add-iam-policy-binding $DuAn --member="serviceAccount:$TaiKhoanChay" --role=roles/cloudsql.client --condition=None | Out-Null
    foreach ($s in @("kho-hstl-secret-key", "kho-hstl-db-password")) {
        G secrets add-iam-policy-binding $s --member="serviceAccount:$TaiKhoanChay" --role=roles/secretmanager.secretAccessor | Out-Null
    }
    foreach ($k in @($KhoTep, $KhoChuyen)) {
        G storage buckets add-iam-policy-binding "gs://$k" --member="serviceAccount:$TaiKhoanChay" --role=roles/storage.objectAdmin | Out-Null
    }
    Ghi "Xong hạ tầng. Bước tiếp: -Buoc UngDung"
}

function AnhHienTai {
    $anh = & gcloud run services describe $DichVu --region=$Vung --project $DuAn --format="value(spec.template.spec.containers[0].image)"
    if ($LASTEXITCODE -ne 0 -or -not $anh) { throw "Chưa có dịch vụ $DichVu (chạy -Buoc UngDung trước)" }
    return $anh
}

function TaoJob([string]$ten, [string]$anh, [string[]]$them) {
    $hanhDong = if (GThu run jobs describe $ten --region=$Vung) { "update" } else { "create" }
    G run jobs $hanhDong $ten --region=$Vung "--image=$anh" "--service-account=$TaiKhoanChay" `
        "--set-cloudsql-instances=$KetNoi" "--env-vars-file=$(TepBienMoiTruong)" "--set-secrets=$BiMat" `
        --memory=2Gi --cpu=1 --max-retries=0 --task-timeout=3600 @them
}

function ChayLenh([string[]]$lenh) {
    # Chạy một lệnh manage.py trên job kho-hstl-lenh và chờ xong
    G run jobs execute $JobLenh --region=$Vung --wait "--args=$($lenh -join ',')"
}

function TrienKhaiDichVu {
    Ghi "Build ảnh từ mã nguồn (Cloud Build) và chạy trên Cloud Run"
    Push-Location $DuAnGoc
    try {
        G run deploy $DichVu --source . --region=$Vung "--service-account=$TaiKhoanChay" `
            "--add-cloudsql-instances=$KetNoi" "--env-vars-file=$(TepBienMoiTruong)" "--set-secrets=$BiMat" `
            --memory=2Gi --cpu=1 --min-instances=0 --max-instances=1 --concurrency=40 --timeout=60 `
            --allow-unauthenticated --quiet
    } finally { Pop-Location }
    $anh = AnhHienTai
    TaoJob $JobLenh $anh @("--command=python", "--args=manage.py,check")
    return $anh
}

function TrienKhaiFirebase {
    Ghi "Firebase Hosting: tệp giao diện tĩnh + chuyển mọi yêu cầu khác sang Cloud Run"
    $public = Join-Path $PSScriptRoot "public"
    if (Test-Path $public) { Remove-Item $public -Recurse -Force }
    New-Item -ItemType Directory -Path (Join-Path $public "static") | Out-Null
    $env:STATIC_ROOT = Join-Path $public "static"
    $py = Join-Path $DuAnGoc "venv\Scripts\python.exe"
    try {
        & $py (Join-Path $DuAnGoc "manage.py") collectstatic --noinput -v 0
        if ($LASTEXITCODE -ne 0) { throw "collectstatic lỗi" }
    } finally { Remove-Item Env:\STATIC_ROOT }

    $fb = Get-Command firebase -ErrorAction SilentlyContinue
    $fbExe = if ($fb) { $fb.Source } else { Join-Path $PSScriptRoot "firebase.exe" }
    if (-not (Test-Path $fbExe)) {
        Write-Host "   Tải Firebase CLI bản chạy độc lập cho Windows"
        Invoke-WebRequest -Uri "https://firebase.tools/bin/win/instant/latest" -OutFile $fbExe -UseBasicParsing
    }
    Push-Location $PSScriptRoot
    try {
        & $fbExe deploy --only hosting --project $DuAn --non-interactive
        if ($LASTEXITCODE -ne 0) { throw "firebase deploy lỗi (đã đăng nhập bằng 'firebase login' chưa?)" }
    } finally { Pop-Location }
}

function UngDung {
    $anh = TrienKhaiDichVu
    Ghi "Tạo bảng (migrate). Bỏ qua bước này nếu sắp chuyển dữ liệu cũ: dùng -Buoc ChuyenDuLieu trên CSDL trống."
    if ($KhongMigrate) { Write-Host "   Bỏ qua migrate (-KhongMigrate)" } else { ChayLenh @("manage.py", "migrate", "--noinput") }
    TrienKhaiFirebase
    Ghi "Xong. Mở https://$DuAn.web.app"
}

function CapNhat {
    TrienKhaiDichVu | Out-Null
    ChayLenh @("manage.py", "migrate", "--noinput")
    TrienKhaiFirebase
    Ghi "Đã cập nhật. Mở https://$DuAn.web.app"
}

function ChuyenDuLieu {
    if (-not $BanSao -or -not (Test-Path (Join-Path $BanSao "csdl.dump"))) { throw "Thiếu -BanSao <thư mục có csdl.dump>" }
    $anh = AnhHienTai
    Ghi "1. Tải bản sao lưu lên kho tạm gs://$KhoChuyen/ban_sao/"
    GThu storage rm -r "gs://$KhoChuyen/ban_sao" --quiet | Out-Null
    foreach ($f in @("csdl.dump", "media.tar.gz", "SHA256SUMS")) {
        $p = Join-Path $BanSao $f
        if (Test-Path $p) { G storage cp $p "gs://$KhoChuyen/ban_sao/$f" }
    }

    Ghi "2. Job phục hồi (scripts/phuc_hoi_cloud.sh): mã băm, nạp CSDL (chỉ khi còn trống), tệp đính kèm, migrate, kiểm tra nhật ký"
    TaoJob $JobPhucHoi $anh @(
        "--command=bash", "--args=scripts/phuc_hoi_cloud.sh",
        "--add-volume=name=chuyen,type=cloud-storage,bucket=$KhoChuyen,readonly=true",
        "--add-volume-mount=volume=chuyen,mount-path=/mnt/chuyen",
        "--add-volume=name=tep,type=cloud-storage,bucket=$KhoTep",
        "--add-volume-mount=volume=tep,mount-path=/mnt/tep"
    )
    G run jobs execute $JobPhucHoi --region=$Vung --wait
    Ghi "3. Xóa bản sao lưu khỏi kho tạm"
    G storage rm -r "gs://$KhoChuyen/ban_sao" --quiet
    Ghi "Xong. Đăng nhập https://$DuAn.web.app bằng tài khoản cũ, vào Nhật ký > Kiểm tra toàn vẹn."
}

switch ($Buoc) {
    "HaTang" { HaTang }
    "UngDung" { UngDung }
    "ChuyenDuLieu" { ChuyenDuLieu }
    "CapNhat" { CapNhat }
}
