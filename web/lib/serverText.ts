import { currentLanguage } from "@/lib/i18n";

// Câu tiếng Việt do backend trả về (lý do quyết định, yếu tố tín dụng, tên phương án, cảnh báo
// lừa đảo, lý do xếp mức hành động...). Ở chế độ tiếng Anh, đổi sang tiếng Anh theo câu cố định
// hoặc theo mẫu có số; câu chưa biết thì giữ nguyên. Nguồn câu: alune/ml/scoring/credit.py,
// alune/ml/features/core.py, alune/ml/toolbox.py, alune/demo/toolbox.py, alune/policy.py,
// alune/actions.py, alune/scam/rules.yaml, alune/scam/guard.py.

const EXACT: Record<string, string> = {
  "Dừng lại, đừng chuyển tiền": "Stop, don't transfer money",
  "Kiểm tra lại người nhận trước khi chuyển": "Double-check the recipient before transferring",
  "Mình chưa nghe rõ số tiền. Ví dụ: “ăn trưa ba mươi lăm nghìn”.":
    "I didn't catch the amount. Say it in Vietnamese, e.g. “ăn trưa ba mươi lăm nghìn”.",
  // ghi chú giao dịch trong dữ liệu demo
  "Thu nhập làm thêm": "Part-time income",
  "Thanh toán hóa đơn": "Bill payment",
  "Đi ăn cùng bạn": "Meal with friends",
  "Bạn trả lại tiền ăn": "Friend paid back for a meal",
  "Gia hạn gói định kỳ (mô phỏng)": "Subscription renewal (simulated)",
  "Nạp tiết kiệm (Mức A · mô phỏng)": "Savings deposit (Level A · simulated)",
  "Rút tiền heo đất về ví (mô phỏng)": "Piggy bank withdrawal (simulated)",
  "Thanh toán hóa đơn đúng hạn (mô phỏng)": "Bill paid on time (simulated)",
  "Thông tin cơ bản": "Basic info",
  "Thu nhập": "Income",
  "Chi tiêu": "Spending",
  "Mục tiêu tài chính": "Financial goals",
  // lựa chọn trong hồ sơ (lib/profile.ts), lưu bằng tiếng Việt
  "Sinh viên": "Student",
  "Nhân viên văn phòng": "Office worker",
  "Kinh doanh tự do": "Self-employed",
  "Lương": "Salary",
  "Kinh doanh": "Business",
  "Trợ cấp gia đình": "Family allowance",
  "Đầu tư": "Investments",
  "Hàng tuần": "Weekly",
  "Hàng tháng": "Monthly",
  "Không cố định": "Irregular",
  "Tiết kiệm tiền": "Save money",
  "Kiểm soát chi tiêu": "Control spending",
  "Trả nợ": "Pay off debt",
  "Mua điện thoại/laptop": "Buy a phone/laptop",
  "Du lịch": "Travel",
  "Xây dựng quỹ khẩn cấp": "Build an emergency fund",
  "Thành viên mới": "New member",
  // mức đánh giá (lib/insights.ts)
  "Tốt": "Good",
  "Trung bình": "Fair",
  "Cần cải thiện": "Needs work",
  "Rất khỏe": "Very healthy",
  "Khá ổn": "Fairly good",
  "Cần chú ý": "Needs attention",
  "Tỷ lệ tiết kiệm": "Savings rate",
  "Tuân thủ ngân sách": "Budget adherence",
  "Chi tiêu ổn định": "Steady spending",
  "Kỷ luật heo đất": "Piggy bank habit",
  // tên danh mục (lib/categories.ts, ngân sách trong hồ sơ)
  "Làm thêm": "Part-time income",
  "Gia đình gửi": "Family support",
  "Cước điện thoại": "Phone & Data",
  "Điện nước": "Utilities",
  "Học phí": "Tuition",
  "Ăn uống": "Food & Dining",
  "Mua sắm": "Shopping",
  "Giải trí": "Entertainment",
  "Di chuyển": "Transport",
  "Nhận tiền": "Money received",
  "Chuyển tiền": "Transfer out",
  "Rút heo đất": "Piggy withdrawal",
  "Khác": "Other",
  "Nhà ở": "Housing",
  "Học tập": "Education",
  "Sức khỏe": "Health",
  "Hóa đơn": "Bills",
  "Viễn thông": "Telecom",
  "Lưu trữ": "Storage",
  "Tiện ích": "Utilities",
  // tên trong dữ liệu nhân vật demo (backend/data/personas.json): tên chung, không phải tên riêng
  "Vé xe buýt": "Bus ticket",
  "Xe ôm công nghệ": "Ride-hailing bike",
  "Quán cơm sinh viên": "Student rice shop",
  "Quán cà phê Góc Phố (lương làm thêm)": "Góc Phố café (part-time pay)",
  "Tiệm bánh mì": "Bánh mì shop",
  "Trà sữa gần trường": "Milk tea near campus",
  "Quán phở": "Phở shop",
  "Nhà mạng di động": "Mobile carrier",
  "Cửa hàng tiện lợi": "Convenience store",
  "Shop quần áo": "Clothing shop",
  "Điện nước phòng trọ": "Room electricity & water",
  "Căng tin trường": "Campus canteen",
  "Rạp chiếu phim": "Cinema",
  "Quán nướng": "BBQ restaurant",
  "Đổ xăng": "Fuel",
  "Quán cà phê": "Café",
  "Cửa hàng phụ kiện": "Accessories shop",
  "Sàn thương mại điện tử": "Online marketplace",
  "Trò chơi trực tuyến": "Online games",
  "Mỹ phẩm online": "Online cosmetics",
  "Gia đình": "Family",
  "Khách hàng thiết kế tự do": "Freelance design client",
  "Phụ huynh học sinh (dạy kèm)": "Tutoring student's parent",
  "Quỹ dự phòng": "Emergency fund",
  "Học phí kỳ sau": "Next term's tuition",
  "Đại học Kinh tế": "University of Economics",
  "Gói cước 4G Viettel": "Viettel 4G plan",
  "Gói sinh viên ưu đãi": "Student discount plan",
  "Tự động gia hạn mỗi 30 ngày": "Auto-renews every 30 days",
  "Nạp heo đất hàng tuần": "Weekly piggy bank top-up",
  "Kiểm tra hóa đơn điện nước & nhà mạng": "Check utility & phone bills",
  "Chủ nhật · 20:00": "Sunday · 20:00",
  "Hàng ngày · 09:00": "Daily · 09:00",
  // credit.py: yếu tố từ lịch sử trả hóa đơn
  "Không có tháng nào trả hóa đơn trễ.": "No month with a late bill.",
  "Có tháng trả hóa đơn trễ hạn.": "Some months had a late bill.",
  "Tháng gần nhất bạn trả hóa đơn đúng hạn.": "You paid last month's bills on time.",
  "Tháng gần nhất có hóa đơn trễ.": "Last month had a late bill.",
  "Bạn không trả trễ nhiều hơn trước.": "You are not paying late more often than before.",
  "Gần đây bạn trả trễ nhiều hơn trước.": "You have been paying late more often recently.",
  "Bạn trả đủ các hóa đơn.": "You pay your bills in full.",
  "Có hóa đơn chưa được trả.": "Some bills were not paid.",
  "Tháng nào bạn cũng trả đủ hóa đơn.": "You paid all bills every month.",
  "Có tháng bạn chưa trả đủ hóa đơn.": "Some months had unpaid bills.",
  "Bạn trả đủ hóa đơn đều các tháng.": "You paid all bills consistently.",
  "Ít tháng trả đủ hóa đơn.": "Few months with all bills paid.",
  "Không có tháng nào bỏ trả hóa đơn.": "No month with bills left unpaid.",
  "Có tháng không trả hóa đơn nào.": "Some months had no bill paid.",
  "Không có tháng nào chi nhiều hơn thu.": "No month with spending above income.",
  "Không có hóa đơn nào trễ hạn.": "No late bills.",
  "Tháng gần nhất có hóa đơn trả trễ": "Last month had a late bill",
  "Tháng gần nhất trả hóa đơn đúng hạn": "Last month's bills paid on time",
  "Trả trễ nhiều hơn trước": "Paying late more often than before",
  "Trả trễ ít hơn hoặc bằng trước": "Paying late no more than before",
  // lộ trình lên bậc
  "Trả đúng hạn 3 kỳ trả góp đầu tiên": "Pay your first 3 installments on time",
  "Trả mọi hóa đơn đúng hạn trong 6 tháng tới": "Pay every bill on time for the next 6 months",
  "Giữ mua sắm bốc đồng dưới 20% chi tiêu": "Keep impulse shopping under 20% of spending",
  "Trả đúng hạn": "On-time payments",
  "Tháng có thu nhập làm thêm": "Months with part-time income",
  "Tháng chi nhiều hơn thu": "Months spending more than income",
  "Hóa đơn trễ hạn": "Late bills",
  "Nạp heo đất": "Piggy bank deposits",
  "Chi tiêu bốc đồng": "Impulse spending",
  // quyết định và phương án
  "Bạn đang ở bậc T0, vì vậy nên tích lũy trước rồi mới mua trả góp.":
    "You are at tier T0, so it is safer to save first before buying on installments.",
  "Tích lũy trước rồi mới mua": "Save first, then buy",
  "Hoãn mua, giữ quỹ dự phòng": "Wait and keep your emergency fund",
  // lý do xếp mức hành động (policy.py)
  "Nạp vào heo đất của chính bạn, hoàn tác được.": "Deposit into your own piggy bank, can be undone.",
  "Rút tiền tiết kiệm từ heo đất về ví cần xác nhận bằng PIN.":
    "Moving savings from a piggy bank back to the wallet needs your PIN.",
  "Trả góp trong hạn mức code đã tính cho bạn.": "Installment within the limit calculated for you.",
  "Người nhận quen, số tiền trong mức bình thường.": "Known recipient, usual amount.",
  "Lần đầu bạn chuyển cho người này.": "First time you send money to this person.",
  "Nội dung chuyển tiền có vài dấu hiệu cần kiểm tra lại.":
    "The transfer note has a few signs worth checking.",
  "Tài khoản nhận nằm trong danh sách bị báo cáo lừa đảo.":
    "The receiving account is on the reported-scam list.",
  "Số tài khoản này xuất hiện trong tin nhắn lừa đảo bạn vừa kiểm tra.":
    "This account number appears in the scam message you just checked.",
  "Nội dung chuyển tiền có dấu hiệu lừa đảo rõ ràng.": "The transfer note shows clear scam signs.",
  "Code khuyên tích lũy trước, chưa nên trả góp khoản này.":
    "The plan says save first; installments are not advised for this.",
  "Không có phương án trả góp này cho số tiền đó.": "This installment option is not available for that amount.",
  "Khoản trả mỗi tháng vượt ngưỡng an toàn so với thu nhập tháng thấp nhất.":
    "The monthly payment is above the safe share of your lowest monthly income.",
  "Phương án trả góp không hợp lệ.": "Invalid installment option.",
  "Nếu nghi bị lừa, gọi ngay tổng đài chính thức của ví hoặc ngân hàng, và báo công an qua số 113.":
    "If you suspect a scam, call your wallet's or bank's official hotline and report it to the police (113).",
  "Đã chặn: rủi ro tăng khi kiểm tra lại.": "Blocked: the risk went up when checked again.",
  "Đã ghi nhận đăng ký trả góp (mô phỏng).": "Installment plan recorded (simulated).",
  // lời khuyên lừa đảo (guard.py)
  "Đừng chuyển tiền. Đây là kịch bản lừa đảo quen thuộc; hãy chặn người gửi và báo cáo tin nhắn.":
    "Do not transfer money. This is a well-known scam script; block and report the sender.",
  "Chưa nên chuyển tiền. Hãy tự kiểm tra lại người gửi qua kênh chính thức trước.":
    "Don't transfer yet. Check the sender through an official channel first.",
  "Chưa thấy dấu hiệu lừa đảo rõ ràng, nhưng vẫn kiểm tra kỹ người nhận trước khi chuyển.":
    "No clear scam signs, but always double-check the recipient before transferring.",
  "Bộ phân loại tin nhắn đánh giá tin này giống tin lừa đảo hoặc tin rác":
    "The message classifier rates this as similar to scam or spam messages",
  "Dấu hiệu lừa vay: đòi tiền trước khi giải ngân.": "Loan scam sign: asks for money before paying out.",
  "Có dấu hiệu giả danh cơ quan hoặc tổ chức.": "Signs of impersonating an authority or organization.",
  "Có dấu hiệu dụ lấy thông tin đăng nhập hoặc mã xác thực.": "Signs of phishing for login details or codes.",
  "Dấu hiệu lừa việc làm, làm nhiệm vụ.": "Job or task scam signs.",
  "Dấu hiệu lừa trúng thưởng, quà tặng.": "Prize or gift scam signs.",
  "Người quen nhắn nhờ chuyển tiền gấp: hãy gọi điện kiểm tra.":
    "A friend urgently asking for money: call them to check first.",
  "Dấu hiệu shop giả: đòi cọc hoặc chuyển khoản trước.": "Fake shop signs: asks for a deposit or prepayment.",
  "Hứa lãi cao bất thường.": "Promises unusually high returns.",
  "Tin quảng cáo từ nguồn chưa rõ.": "Advertisement from an unknown source.",
  "Mô hình đánh giá tin nhắn đáng ngờ.": "The model rates this message as suspicious.",
  // lý do của từng luật lừa đảo (rules.yaml)
  "Bên cho vay hoặc trao thưởng hợp pháp không thu phí trước khi giải ngân hay trả thưởng.":
    "Legitimate lenders or prize givers never charge a fee before paying out.",
  "Yêu cầu chuyển tiền vào một số tài khoản do người nhắn đưa ra.":
    "Asks you to send money to an account number the sender gives.",
  "Không ai có quyền xin mã OTP, mật khẩu hay mã PIN của bạn, kể cả ngân hàng hay nhân viên ví.":
    "No one may ask for your OTP, password or PIN, not even your bank or wallet staff.",
  "Xưng là công an, tòa án hay cơ quan nhà nước qua tin nhắn; cơ quan thật làm việc bằng giấy mời chính thức.":
    "Claims to be the police, a court or a state agency by message; real agencies send official letters.",
  "Dọa liên quan vụ án, rửa tiền, lệnh bắt để làm bạn sợ và làm theo.":
    "Threatens you with a case, money laundering or arrest to scare you into acting.",
  "Nhắc tên ngân hàng, ví hoặc dịch vụ quen thuộc; kẻ gian hay mượn tên này để tạo lòng tin.":
    "Mentions a familiar bank, wallet or service; scammers borrow these names to gain trust.",
  "Dọa khóa tài khoản, thẻ hay SIM để giục bạn làm theo ngay.":
    "Threatens to lock your account, card or SIM to rush you.",
  "Yêu cầu xác minh hay cập nhật thông tin qua tin nhắn; ngân hàng thật chỉ yêu cầu trong ứng dụng chính thức.":
    "Asks you to verify or update details by message; real banks only ask inside their official app.",
  "Tin nhắn có đường link; đừng bấm link lạ, hãy tự mở ứng dụng chính thức.":
    "The message has a link; don't tap unknown links, open the official app yourself.",
  "Hứa cho vay ngay, không thẩm định, nợ xấu vẫn vay là dấu hiệu quen của tín dụng đen và app vay lừa đảo.":
    "Instant loans with no checks, even with bad credit, are classic signs of loan sharks and scam apps.",
  "Việc nhẹ lương cao, làm nhiệm vụ, cộng tác viên online là kịch bản lừa nạp tiền rất phổ biến.":
    "Easy high-paying jobs, online tasks or 'collaborator' roles are a very common deposit scam.",
  "Bắt nạp hoặc đặt cọc trước mới được nhận việc, nhận hàng hay rút tiền.":
    "Requires a deposit before you get the job, the goods or your money.",
  "Hứa lãi cao, cam kết lợi nhuận hay \"không lỗ\" là dấu hiệu lừa đầu tư.":
    "Promising high or guaranteed returns ('no loss') is an investment scam sign.",
  "Báo trúng thưởng hay quà tri ân bất ngờ thường dẫn tới đòi phí hoặc link lấy thông tin.":
    "Surprise prizes or gifts usually lead to a fee or a link that steals your details.",
  "Người quen nhắn nhờ chuyển tiền gấp vì tai nạn, viện phí; hãy gọi điện trực tiếp kiểm tra trước.":
    "A friend asking for urgent money for an accident or hospital bill: call them directly first.",
  "Giục làm ngay, sắp hết hạn, kẻ gian không muốn bạn có thời gian suy nghĩ.":
    "Pushes you to act now before a deadline, so you have no time to think.",
  "Kéo bạn sang Zalo, Telegram hay nhắn riêng để tránh kênh chính thức.":
    "Moves you to Zalo, Telegram or private chat to avoid official channels.",
  "Yêu cầu cài ứng dụng ngoài kho chính thức hay ứng dụng điều khiển từ xa có thể làm mất toàn bộ tiền trong tài khoản.":
    "Installing apps from outside the official store or remote-control apps can empty your account.",
  "Bảo cài ứng dụng qua đường link gửi trong tin nhắn; chỉ cài ứng dụng từ CH Play hoặc App Store.":
    "Tells you to install an app from a link; only install apps from Google Play or the App Store.",
  "Dặn giữ bí mật, không kể với người thân để cô lập bạn.":
    "Tells you to keep it secret from family, to isolate you.",
  "Quảng cáo cá cược, nhà cái là tin rác và thường gắn với lừa đảo.":
    "Betting and gambling ads are spam and often tied to scams.",
  "Mượn tên ngân hàng hoặc ví, dọa khóa hay đòi xác minh, rồi đưa link hoặc xin mã. Đây là kịch bản giả mạo ngân hàng.":
    "Uses a bank or wallet name, threatens a lock or asks to verify, then sends a link or asks for a code: a bank impersonation scam.",
  "Giả danh cơ quan chức năng kèm dọa nạt hoặc đòi tiền, đòi thông tin. Cơ quan thật không làm việc qua tin nhắn.":
    "Impersonates an authority with threats or demands for money or details. Real agencies don't work by message.",
  "Việc online kèm yêu cầu nạp hoặc chuyển tiền trước, đúng kịch bản lừa làm nhiệm vụ.":
    "An online job that asks you to deposit or transfer money first: the task scam script.",
  "Hứa vay dễ kèm đòi chuyển tiền hoặc kéo sang nhắn riêng, đúng kịch bản app vay lừa đảo.":
    "Easy loan promises plus a transfer request or private chat: the scam loan app script.",
  "Đòi cọc hoặc chuyển khoản trước vào tài khoản cá nhân khi mua hàng online.":
    "Asks for a deposit or prepayment to a personal account when shopping online.",
  "Báo trúng thưởng rồi đòi tiền, đòi mã hoặc đưa link.":
    "Announces a prize, then asks for money, a code or sends a link.",
};

const PATTERNS: [RegExp, string][] = [
  [/^Bạn có thu nhập làm thêm (\d+)\/(\d+) tháng\.$/, "You had part-time income in $1/$2 months."],
  [/^Chỉ (\d+)\/(\d+) tháng có thu nhập làm thêm \(cần ít nhất (\d+)\)\.$/, "Only $1/$2 months with part-time income (need at least $3)."],
  [/^(\d+)\/(\d+) tháng chi nhiều hơn thu\.$/, "$1/$2 months spending more than income."],
  [/^(\d+)\/(\d+) tháng bạn chi nhiều hơn thu \(tối đa (\d+)\)\.$/, "You spent more than you earned in $1/$2 months (max $3)."],
  [/^Có (\d+) hóa đơn trễ hạn\.$/, "$1 late bill(s)."],
  [/^Có (\d+) hóa đơn trễ hạn trong (\d+) tháng \(tối đa (\d+)\)\.$/, "$1 late bill(s) in $2 months (max $3)."],
  [/^(\d+)\/(\d+) tháng có hóa đơn trả trễ$/, "$1/$2 months with a late bill"],
  [/^Trung bình trả (\d+)% số hóa đơn$/, "Pays $1% of bills on average"],
  [/^Tháng thấp nhất trả (\d+)% số hóa đơn$/, "Lowest month: $1% of bills paid"],
  [/^(\d+)\/(\d+) tháng trả đủ hóa đơn$/, "$1/$2 months with all bills paid"],
  [/^(\d+)\/(\d+) tháng không trả hóa đơn nào$/, "$1/$2 months with no bill paid"],
  [/^(\d+)\/(\d+) tháng có thu nhập$/, "$1/$2 months with income"],
  [/^Chỉ (\d+)\/(\d+) tháng có thu nhập\.$/, "Only $1/$2 months with income."],
  [/^Thu nhập tháng thấp nhất: (.+)$/, "Lowest monthly income: $1"],
  [/^(\d+) hóa đơn trễ hạn trong (\d+) tháng$/, "$1 late bill(s) in $2 months"],
  [/^(\d+)\/(\d+) tháng chi nhiều hơn thu$/, "$1/$2 months spending more than income"],
  [/^(\d+)% chi tiêu là mua sắm bốc đồng\.?$/, "$1% of spending is impulse shopping"],
  [/^Nạp heo đất (\d+) lần trong (\d+) tháng$/, "$1 piggy bank deposits in $2 months"],
  [/^Có thu nhập làm thêm trong (\d+) tháng liên tiếp nữa$/, "Have part-time income for $1 more month(s) in a row"],
  [/^Giữ chi tiêu thấp hơn thu nhập trong (\d+) tháng tới$/, "Keep spending below income for the next $1 month(s)"],
  [/^Nạp heo đất (.+) mỗi tuần trong (\d+) tuần$/, "Save $1 in your piggy bank every week for $2 weeks"],
  [/^Bậc (T\d), khả năng trễ hạn ước tính (.+)$/, "Tier $1, estimated chance of paying late $2"],
  [/^Lên bậc (T\d) sau khoảng (\d+) tuần nếu làm theo lộ trình$/, "Reach tier $1 in about $2 weeks by following the plan"],
  [/^Hạn mức bậc (T\d): (.+); món hàng (.+)$/, "Tier $1 limit: $2; item $3"],
  [/^(\d+)\/(\d+) tháng gần đây bạn chi nhiều hơn thu\.$/, "You spent more than you earned in $1 of the last $2 months."],
  [/^Bạn có thu nhập đều (\d+)\/(\d+) tháng\.$/, "Steady income in $1/$2 months."],
  [/^Hạn mức bậc (T\d) là (.+)\.$/, "The tier $1 limit is $2."],
  [/^Món này vượt hạn mức (.+) của bậc (T\d)\.$/, "This item is above the $1 limit of tier $2."],
  [/^Trả thẳng (.+)$/, "Pay in full: $1"],
  [/^Trả góp (\d+) kỳ$/, "$1-month installment"],
  [/^Số tiền lớn hơn (.+) lần mức bạn thường chuyển \((.+)\)\.$/, "The amount is more than $1 times what you usually send ($2)."],
  [/^Số tiền trên (.+)\.$/, "Amount above $1."],
  [/^Heo đất: (.+)$/, "Piggy bank: $1"],
  [/^Đã ghi nhận chuyển (.+) \(mô phỏng\)\.$/, "Transfer of $1 recorded (simulated)."],
  [/^Đã nạp (.+) vào heo đất \(mô phỏng\)\.$/, "Deposited $1 into the piggy bank (simulated)."],
  [/^Đã rút (.+) từ heo đất về ví \(mô phỏng\)\.$/, "Moved $1 from the piggy bank to the wallet (simulated)."],
];

/** Câu backend trả về, theo ngôn ngữ đang chọn. */
export function serverText(text: string | null | undefined): string {
  if (!text) return "";
  if (currentLanguage() !== "en") return text;
  const piggy = text.match(/^Heo đất:? (.+)$/);
  if (piggy) return `Piggy bank: ${serverText(piggy[1])}`;
  // alune/voice.py: hỏi lại phần chưa nghe rõ
  const heard = text.match(/^Mình chưa nghe rõ (.+?)\. Bạn nói lại hoặc gõ vào ô nhé\./);
  if (heard) {
    const what: Record<string, string> = {
      "số tiền": "the amount",
      "người nhận": "the recipient",
      "số tài khoản của người nhận": "the recipient's account number",
    };
    const parts = heard[1].split(" và ").map((part) => what[part] ?? part);
    return `I didn't catch ${parts.join(" and ")}. Please say it again or type it in.`;
  }
  const exact = EXACT[text.trim()];
  if (exact) return exact;
  for (const [pattern, replacement] of PATTERNS) {
    if (pattern.test(text.trim())) return text.trim().replace(pattern, replacement);
  }
  return text;
}

// Thông báo lỗi tiếng Anh theo mã lỗi của backend (alune/errors.py và các AluneError).
const ERROR_EN: Record<string, string> = {
  already_used: "This action has already been handled.",
  bad_bill_payment: "This bill payment is not valid.",
  bad_category: "This category is not valid.",
  bad_date: "This date is not valid.",
  blocked: "This action is blocked because the risk is high.",
  busy: "Alune is busy right now. Please try again in a moment.",
  receipt_unreadable: "Alune could not read an amount in this photo. Please type it in.",
  receipt_unsupported: "Only JPG, PNG, WEBP or HEIC photos can be read.",
  countdown: "Please wait for the countdown to finish, then confirm.",
  expired: "This request has expired. Please create it again.",
  insufficient_balance: "Your available balance is not enough.",
  insufficient_piggy: "The piggy bank does not have that much saved.",
  locked_transaction: "This transaction cannot be changed.",
  missing_recipient: "Recipient is missing.",
  needs_strong_confirm: "This action now needs a stronger confirmation.",
  not_found: "Not found.",
  not_own_piggy: "You can only use your own piggy bank.",
  not_owner: "This action does not belong to your session.",
  not_undoable: "This action cannot be undone.",
  pin_format: "The PIN must be 6 digits.",
  pin_locked: "Too many wrong PINs. Confirmation is locked for a while.",
  pin_not_set: "Please set your demo PIN first.",
  pin_too_easy: "This PIN is too easy to guess. Please choose another.",
  reason_required: "Please tell us the reason for this transfer.",
  session_expired: "Your session has expired. Please sign in again.",
  too_many_records: "Too many records in this session.",
  tts_unavailable: "Voice playback is not available.",
  unauthorized: "Please sign in again.",
  undo_expired: "The undo window has passed.",
  unknown_persona: "Unknown demo account.",
  wrong_code: "The confirmation code is not correct.",
  wrong_pin: "Wrong PIN.",
  too_many_requests: "Too many requests. Please wait a moment.",
  bad_request: "Some input is not valid.",
  http_error: "The request could not be completed.",
  internal_error: "Something went wrong on the server. Please try again.",
};

/** Câu lỗi để hiển thị: tiếng Anh theo mã khi đang ở chế độ tiếng Anh. */
export function errorText(code: string | undefined, message: string): string {
  if (currentLanguage() !== "en" || !code) return message;
  const en = ERROR_EN[code];
  if (!en) return message;
  const reqId = message.match(/\(mã #([^)]+)\)$/);
  return reqId ? `${en} (ref #${reqId[1]})` : en;
}
