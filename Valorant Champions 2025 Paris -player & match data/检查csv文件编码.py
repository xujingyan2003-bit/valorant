import os
import chardet

# 获取当前目录
current_dir = os.path.dirname(os.path.abspath(__file__))

# 查找所有 CSV 文件
csv_files = [f for f in os.listdir(current_dir) if f.endswith('.csv')]

print(f"检测到 {len(csv_files)} 个 CSV 文件\n")
print("-" * 60)

# 检测每个 CSV 文件的编码
for csv_file in sorted(csv_files):
    file_path = os.path.join(current_dir, csv_file)
    
    # 读取文件的一部分来检测编码
    with open(file_path, 'rb') as f:
        raw_data = f.read(100000)  # 读取前 100KB
    
    # 使用 chardet 检测编码
    result = chardet.detect(raw_data)
    
    encoding = result['encoding']
    confidence = result['confidence']
    
    print(f"文件: {csv_file}")
    print(f"  编码: {encoding}")
    print(f"  置信度: {confidence:.2%}")
    print()

print("-" * 60)
