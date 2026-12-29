from django.db import migrations

BANG = ("kkdt_dot", "kkdt_sukien")


class Migration(migrations.Migration):
    """Bật Row Level Security, không có chính sách nào: nếu Data API của Supabase còn mở thì khóa công khai cũng không
    đọc được dòng nào. Ứng dụng kết nối bằng chủ bảng nên không bị ảnh hưởng."""

    dependencies = [("kkdt", "0001_initial")]
    operations = [migrations.RunSQL([f"ALTER TABLE {b} ENABLE ROW LEVEL SECURITY" for b in BANG],
                                    [f"ALTER TABLE {b} DISABLE ROW LEVEL SECURITY" for b in BANG])]
