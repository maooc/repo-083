# 轻量搜索索引服务

一个基于 Python Flask + SQLite 的轻量级搜索索引服务，支持文档入库、倒排索引、关键词搜索和重建索引。

## 功能特性

- **文档管理**：支持文档的增删改查
- **倒排索引**：基于词项的倒排索引，记录词项、文档ID、出现次数和字段类型
- **关键词搜索**：支持关键词搜索，按相关性排序
- **过滤功能**：支持按文档类型和标签过滤
- **重建索引**：支持完整索引重建
- **模块化设计**：分词器、索引器、检索器独立拆分，易于扩展

## 技术栈

- **Python 3.x**
- **Flask**：Web 框架
- **Flask-SQLAlchemy**：ORM 层
- **SQLite**：数据库存储
- **pytest**：测试框架

## Docker 运行方式

### 构建镜像

```bash
docker build -t flask-search-service .
```

### 运行容器

注意：宿主机端口使用分配的 18083 端口

```bash
docker run -d -p 18083:5000 --name docker-question-083 flask-search-service
```

### 验证服务

健康检查：

```bash
curl -fsS http://127.0.0.1:18083/api/health
```

### 运行测试

```bash
docker exec docker-question-083 pytest -q
```

### 验证 Git 状态

```bash
docker exec docker-question-083 git status --short
```

### 停止和清理

```bash
docker rm -f docker-question-083
```

## API 接口

### 基础路径

所有 API 接口的基础路径为：`/api`

### 健康检查

**GET** `/api/health`

检查服务健康状态。

**响应示例：**
```json
{
  "status": "healthy",
  "timestamp": "2024-01-01T00:00:00.000000"
}
```

### 文档管理

#### 创建文档

**POST** `/api/documents`

创建新文档并自动索引。

**请求体：**
```json
{
  "title": "文档标题",
  "content": "文档正文内容",
  "doc_type": "文档类型（可选，如 tutorial, guide, article）",
  "tags": ["标签1", "标签2", "标签3"]
}
```

#### 获取文档

**GET** `/api/documents/<document_id>`

获取单个文档详情。

#### 更新文档

**PUT** `/api/documents/<document_id>`

更新文档并同步更新索引。

#### 删除文档

**DELETE** `/api/documents/<document_id>`

删除文档并清理相关索引。

#### 批量导入文档

**POST** `/api/documents/batch`

一次提交多篇文档进行批量导入。

#### 列出文档

**GET** `/api/documents`

列出所有文档（用于管理和调试）。

### 搜索接口

**GET** `/api/search`

执行关键词搜索。

**查询参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| q | string | 是 | 搜索关键词 |
| doc_type | string | 否 | 按文档类型过滤 |
| tags | string | 否 | 按标签过滤，多个标签用逗号分隔 |
| limit | int | 否 | 返回数量限制，默认 100 |
| offset | int | 否 | 分页偏移量，默认 0 |

### 索引管理

#### 重建索引

**POST** `/api/index/rebuild`

清空现有索引并重新索引所有文档。

#### 获取统计信息

**GET** `/api/stats`

获取索引和搜索统计信息。

## 使用示例

### 1. 启动服务（已完成）

服务已在 `http://127.0.0.1:18083` 启动

### 2. 添加文档

```bash
curl -X POST http://127.0.0.1:18083/api/documents \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Python 编程入门",
    "content": "Python 是一种简单易学的编程语言，广泛用于数据科学、Web 开发等领域。",
    "doc_type": "tutorial",
    "tags": ["python", "programming", "beginner"]
  }'
```

### 3. 搜索文档

```bash
curl "http://127.0.0.1:18083/api/search?q=python"
```

### 4. 重建索引

```bash
curl -X POST http://127.0.0.1:18083/api/index/rebuild
```

### 5. 获取统计信息

```bash
curl http://127.0.0.1:18083/api/stats
```

## 许可证

本项目仅供学习和参考使用。

---

**注意**：本项目是一个轻量级的搜索索引服务，适合小型应用和学习用途。对于大规模生产环境，建议使用专业的搜索引擎如 Elasticsearch。
