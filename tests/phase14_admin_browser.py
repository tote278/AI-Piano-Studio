"""Verify dashboard operations in Edge after provisioning a test admin via CLI."""
import json
import os
import secrets
import sys
from pathlib import Path

from phase14_browser import T, button, native
from playwright.sync_api import expect, sync_playwright


def main(out):
    secret = secrets.token_urlsafe(24)
    with native(admin_secret=secret) as url, sync_playwright() as driver:
        edge=Path(os.environ["ProgramFiles(x86)"])/"Microsoft/Edge/Application/msedge.exe"
        browser=driver.chromium.launch(executable_path=str(edge))
        page=browser.new_page(viewport={"width":1366,"height":768})
        page.goto(url)
        button(page,"Đăng nhập").click()
        page.get_by_label("Tên đăng nhập",exact=True).fill("edge_admin")
        page.get_by_label("Mật khẩu",exact=True).fill(secret)
        button(page,"Vào Studio").click()
        button(page,"Quản trị").click()
        modal=page.get_by_role("dialog",name="Quản trị")
        expect(modal.get_by_text("1.1.0-server-preview.2",exact=True)).to_be_visible()
        modal.get_by_label("Tên đăng nhập").fill("edge_created")
        modal.get_by_label("Tên hiển thị").fill("Created from dashboard")
        modal.get_by_label("Mật khẩu ban đầu").fill(secrets.token_urlsafe(24))
        modal.get_by_role("button",name="Tạo tài khoản").click()
        user=modal.get_by_role("listitem").filter(has_text="Created from dashboard @edge_created")
        expect(user).to_have_count(1)
        user.get_by_role("button",name="Khóa",exact=True).click()
        expect(user.get_by_role("button",name="Mở khóa")).to_be_visible()
        user.get_by_role("button",name="Mở khóa").click()
        expect(user.get_by_role("button",name="Khóa",exact=True)).to_be_visible()
        user.get_by_label("Quota MiB").fill("123")
        user.get_by_role("button",name="Lưu quota").click()
        with page.expect_response(lambda response: response.url.endswith("/api/admin/users") and response.ok):
            user.get_by_role("button",name="Thu hồi phiên").click()
        rows=page.request.get(url+"/api/admin/users").json()
        created=next(r for r in rows if r["username"]=="edge_created")
        assert created["locked"]==0 and created["quota"]==123*1024**2
        assert set(created).isdisjoint({"password_hash","token_hash","token"})
        assert page.request.get(url+"/api/admin/audit").ok
        page.screenshot(path=T/"phase14-admin.png",timeout=12000,animations="disabled")
        browser.close()
    out.write_text(json.dumps({"cliPasswordHidden":True,"adminUI":True,"quotaMiB":123},indent=2),"utf-8")


if __name__=="__main__":
    main(Path(sys.argv[1]))
