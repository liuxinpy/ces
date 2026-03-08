TEST_PLAN=$1
PLAN_ENV=$2
FEISHU_HOST=$3
FEISHU_SECRET=$4
SONAR_URL=$5

# 静态设置的参数
EXPIRE=600
url1="http://test-qa-platform.ewan.cn/test_plans/${TEST_PLAN}/cicd_run/"
echo "url1:$url1"
headers="Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoiYWNjZXNzIiwiZXhwIjoyMTIzNDgwODM4LCJpYXQiOjE2OTE0ODA4MzgsImp0aSI6ImM4YWI4NGMxMmM4ZTQ3ZTE4ZDVkYWY4NDg2ZDM4Y2IzIiwidXNlcl9pZCI6Mn0.LS-GghfjmKbcgimrfm2iZqEH21ErRCEKLYk4j8jhQMA"
data="{\"env\":\"${PLAN_ENV}\",\"plan\":${TEST_PLAN},\"feishu_host\":\"${FEISHU_HOST}\",\"feishu_secret\":\"${FEISHU_SECRET}\",\"sonar_url\":\"${SONAR_URL}\"}"

echo "data: $data"

# 执行测试计划获取返回结果
response1=$(curl -s -i -X POST "$url1" -H "Content-Type: application/json" -H "$headers" -d "$data")

# 使用awk命令提取响应状态码和JSON返回数据
response1_code=$(echo "$response1" | awk '/HTTP/{print $2}')
response1_json=$(echo "$response1" | awk '/\{/{print}')

echo "Response1 status code: $response1_code"

# 判断状态码是否为200，如果不是则退出脚本
if [[ "$response1_code" -ne 200 ]]; then
  echo "Error: Response1 status code is not 200"
  echo "测试计划执行失败"
  exit 1
fi

echo "测试计划开始执行"
