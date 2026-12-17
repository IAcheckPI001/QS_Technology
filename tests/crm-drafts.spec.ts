import { test, expect } from '@playwright/test';

// Kho mới do scripts.widget_lab --drafts tạo. Không chạy trên máy chủ chia sẻ.
test('CRM lab · sửa, học và đọc lại sau khi chuyên gia duyệt', async ({ page }, testInfo) => {
    test.skip(process.env.QS_DRAFT_LAB !== '1', 'Cần lab nháp với dữ liệu F86 riêng');
    test.setTimeout(420000);
    page.setDefaultTimeout(12000);
    const errors: string[] = [];
    const timings: object[] = [];
    page.on('pageerror', err => errors.push(err.message));
    page.on('response', async response => {
        if (response.url().endsWith('/reviews')) {
            const action = response.request().postDataJSON().action;
            if (response.status() !== 200) console.log(action, response.status(), await response.text());
        }
    });
    await page.goto('http://127.0.0.1:5286');
    await expect(page.getByText(/Qwen cục bộ|Đọc nguyên văn nguồn F86/)).toBeVisible();
    const frame = page.locator('iframe[title="QS Chat"]');
    const chat = frame.contentFrame();
    const input = chat.getByLabel('Tin nhắn của bạn');
    const button = (name: string) => chat.getByRole('button', { name, exact: true }).last();
    const login = async (role?: string) => {
        if (role) {
            await page.setViewportSize({width:1280,height:860});
            await page.getByRole('button', { name: role, exact: true }).click();
            await expect(page.getByRole('status')).toContainText(role);
        }
        await chat.locator('button[aria-expanded=false]').click();
        await expect(input).toBeVisible();
    };
    const question = 'F86 có bao nhiêu trục?';
    const ask = async () => {
        await input.fill(question);
        await input.press('Enter');
        await expect(button('Sửa')).toBeVisible({timeout: 15000});
    };
    const save = async (action: string) => {
        const start = Date.now();
        const response = page.waitForResponse(r => r.url().endsWith('/reviews')
            && r.request().postDataJSON().action === action, {timeout: 110000});
        await button('Lưu và xác nhận').click();
        const result = await response;
        const data = await result.json();
        const record = { action, ms: Date.now() - start, status: data.status, answer: data.answer,
            owner: data.approved_by, version: data.version, clarification: data.clarification };
        console.log(record);
        timings.push(record);
        expect(result.status(), JSON.stringify(data)).toBe(200);
        if (action === 'draft') {
            expect(data.clarification).toBe('');
            await expect(chat.getByLabel('Bản nháp để duyệt')).toHaveValue(data.answer);
        }
        return data;
    };
    const notes = chat.getByPlaceholder('Nhập nội dung cần sửa');
    const shot = async (name: string) => { await frame.screenshot({path: testInfo.outputPath(name + '.png')}); };
    await login();
    await ask();
    await button('Sửa').click();
    await expect(notes).toHaveValue('');
    await expect(input).toBeHidden();
    await expect(button('Lưu và xác nhận')).toBeDisabled();
    await shot('notes');
    await notes.fill('Bỏ câu Dữ liệu mẫu để kiểm thử. Thêm câu Hãy kiểm tra cấu hình máy.');
    await button('Mở rộng').click();
    await expect(button('Thu gọn')).toBeVisible();
    await notes.press('Escape');
    await expect(notes).toHaveValue(/cấu hình/);
    const staff = await save('draft');
    expect(staff.answer).toMatch(/6 trục/);
    expect(staff.answer).toMatch(/cấu hình/i);
    expect(staff.answer).not.toMatch(/Dữ liệu mẫu/);
    await shot('preview');
    await chat.getByText('Đối chiếu', {exact:true}).click();
    await expect(chat.getByText(/Lần sửa gần nhất/)).toBeVisible();
    await chat.getByText('Đối chiếu', {exact:true}).click();
    await button('Góp ý thêm').click();
    await notes.fill('Giữ đủ thông tin và trình bày thành hai dòng.');
    const next = await save('draft');
    expect(next.answer).toMatch(/6 trục/);
    expect(next.answer).toMatch(/cấu hình/i);
    expect(next.revision).toBe(2);
    await chat.getByLabel('Bản nháp để duyệt').fill('F86 điều khiển 6 trục. Kiểm tra cấu hình máy trước khi dùng.');
    const revised = await save('draft');
    expect(revised.answer).toContain('6 trục');
    expect(revised.answer).toContain('cấu hình');
    expect(await save('draft_confirm')).toMatchObject({answer: revised.answer, version: 1, approved_by: 'staff'});
    await expect(input).toBeVisible();
    await shot('saved');
    await login('Chuyên gia');
    await ask();
    await expect(chat.getByText(revised.answer, {exact:true}).first()).toBeVisible();
    await button('Sửa').click();
    await expect(notes).toHaveValue('');
    await page.setViewportSize({width:390,height:844});
    await notes.fill('Thêm câu Đọc kỹ hướng dẫn vận hành.');
    await button('Mở rộng').click();
    await shot('expanded');
    await button('Thu gọn').click();
    const expert = await save('draft');
    expect(expert.answer).toMatch(/hướng dẫn/i);
    expect(await save('draft_confirm')).toMatchObject({version:2, approved_by:'expert', answer:expert.answer});
    await login('Nhân viên');
    await ask();
    await expect(chat.getByText(expert.answer, {exact:true}).first()).toBeVisible();
    await button('Sửa').click();
    await notes.fill('Thêm câu Kiểm tra thông số.');
    const pending = await save('draft');
    expect(await save('draft_confirm')).toMatchObject({status:'pending',reason:'expert_owned'});
    await shot('pending');
    await login('Chuyên gia');
    await chat.getByRole('button', {name:/Chờ duyệt 1/}).click();
    await page.setViewportSize({width:390,height:844});
    await chat.getByRole('button', {name:/F86/}).click();
    await expect(chat.getByText(/Nhân viên đề xuất/)).toContainText(pending.answer);
    await button('Sửa').click();
    await notes.fill('Thêm câu Đối chiếu tài liệu kỹ thuật.');
    const approved = await save('draft');
    expect(approved.answer).toContain('6 trục');
    expect(approved.answer).toMatch(/tài liệu/i);
    await shot('queue');
    expect(await save('draft_confirm')).toMatchObject({version:3, approved_by:'expert', answer:approved.answer});
    await login('Nhân viên');
    await ask();
    await expect(chat.getByText(approved.answer,{exact:true}).first()).toBeVisible();
    await shot('retrieved');
    expect(errors).toEqual([]);
    await testInfo.attach('drafts.json', {body:JSON.stringify(timings), contentType:'application/json'});
});
