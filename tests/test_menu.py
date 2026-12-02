"""Tests unitaires des helpers de menu WebAurion."""

from __future__ import annotations

from isenlib.menu import (
    MenuNode,
    left_menu_ids,
    parse_sidebar_children,
    parse_submit_params,
    payload_of_page,
    sidebar_update_html,
    update_viewstate_from_ajax,
)


def test_parse_submit_params_extracts_json():
    onclick = (
        "PrimeFaces.addSubmitParam('form',"
        "{'form:sidebar':'form:sidebar','form:sidebar_menuid':'1_2_3'});"
    )
    params = parse_submit_params(onclick)
    assert params["form:sidebar"] == "form:sidebar"
    assert params["form:sidebar_menuid"] == "1_2_3"


def test_parse_submit_params_empty_or_invalid():
    assert parse_submit_params(None) == {}
    assert parse_submit_params("alert(1)") == {}


def test_payload_of_page_collects_inputs():
    html = """
    <html><body>
      <input name="javax.faces.ViewState" value="abc"/>
      <input name="form" value="form"/>
      <input type="submit" name="go" value="Go"/>
    </body></html>
    """
    payload = payload_of_page(html)
    assert payload["javax.faces.ViewState"] == "abc"
    assert payload["form"] == "form"
    assert payload["go"] == "Go"


def test_left_menu_ids():
    html = """
    <div class="ui-slidemenu-content">
      <ul>
        <li class="submenu_42"><span class="ui-menuitem-text">Plannings des groupes</span></li>
        <li><span class="ui-menuitem-text">Sans sous-menu</span></li>
      </ul>
    </div>
    """
    ids = left_menu_ids(html)
    assert ids["Plannings des groupes"] == "42"
    assert "Sans sous-menu" not in ids


def test_parse_sidebar_children_leaf_and_submenu():
    html = """
    <ul>
      <li class="enfants-entierement-charges">
        <span class="ui-menuitem-text">Plannings des groupes</span>
        <ul>
          <li class="submenu_99">
            <span class="ui-menuitem-text">Plannings Années 1</span>
            <a class="item_x"></a>
          </li>
          <li>
            <span class="ui-menuitem-text">Feuille</span>
            <a class="item_7" onclick="PrimeFaces.addSubmitParam('form',{'form:sidebar_menuid':'0_1'});"></a>
          </li>
        </ul>
      </li>
    </ul>
    """
    nodes = parse_sidebar_children(html, ["Plannings des groupes"])
    assert len(nodes) == 2
    by_name = {n.name: n for n in nodes}
    assert by_name["Plannings Années 1"].submenu_id == "99"
    assert by_name["Plannings Années 1"].is_leaf is False
    leaf = by_name["Feuille"]
    assert leaf.is_leaf is True
    assert leaf.menuid == "0_1"
    assert leaf.path == ["Plannings des groupes", "Feuille"]


def test_menu_node_to_dict():
    node = MenuNode(name="X", path=["X"], submit_params={"a": "b"})
    d = node.to_dict()
    assert d["name"] == "X"
    assert d["children"] == []


def test_update_viewstate_from_ajax():
    payload = {"javax.faces.ViewState": "old"}
    ajax = """
    <partial-response>
      <changes>
        <update id="j_id1:javax.faces.ViewState"><![CDATA[new-vs]]></update>
      </changes>
    </partial-response>
    """
    update_viewstate_from_ajax(payload, ajax)
    assert payload["javax.faces.ViewState"] == "new-vs"


def test_sidebar_update_html():
    ajax = """
    <partial-response>
      <changes>
        <update id="form:sidebar"><![CDATA[<div>menu</div>]]></update>
      </changes>
    </partial-response>
    """
    assert sidebar_update_html(ajax) == "<div>menu</div>"
    assert sidebar_update_html("<partial-response/>") == ""
