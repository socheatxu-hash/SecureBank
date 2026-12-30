package edu.securebank.lab

import android.app.Activity
import android.os.Bundle
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.text.InputType
import android.view.Gravity
import android.widget.*
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.text.NumberFormat
import java.util.Locale
import java.util.concurrent.Executors

class MainActivity : Activity() {
    private val base = "http://10.0.2.2:8811"
    private val executor = Executors.newSingleThreadExecutor()
    private lateinit var layout: LinearLayout
    private lateinit var status: TextView
    private var token: String? = null
    private var username = ""
    private var accountId = ""
    private var busy = false
    private val ink = Color.rgb(29,38,67)
    private val muted = Color.rgb(96,106,130)
    private val primary = Color.rgb(58,74,146)
    private val surface = Color.rgb(243,245,250)
    private val paper = Color.WHITE
    private val mint = Color.rgb(193,238,220)

    override fun onCreate(state: Bundle?) { super.onCreate(state); loginScreen() }
    override fun onDestroy() { executor.shutdownNow(); super.onDestroy() }
    private fun dp(n: Int) = (n*resources.displayMetrics.density).toInt()
    private fun rounded(c: Int,r: Int=14) = GradientDrawable().apply { setColor(c); cornerRadius=dp(r).toFloat() }
    private fun row(parent: LinearLayout): LinearLayout = LinearLayout(this).apply {
        orientation=LinearLayout.HORIZONTAL; gravity=Gravity.CENTER_VERTICAL
        parent.addView(this,LinearLayout.LayoutParams(-1,-2))
    }
    private fun card(parent:LinearLayout=layout,color:Int=paper,padding:Int=18,radius:Int=18):LinearLayout {
        val column=LinearLayout(this).apply {
            orientation=LinearLayout.VERTICAL;setPadding(dp(padding),dp(padding),dp(padding),dp(padding));background=rounded(color,radius)
        }
        val lp=LinearLayout.LayoutParams(-1,-2);lp.bottomMargin=dp(12);parent.addView(column,lp)
        return column
    }
    private fun label(value:String,size:Int=15,color:Int=ink,bold:Boolean=false,parent:LinearLayout=layout): TextView {
        val view=TextView(this).apply {
            text=value;textSize=size.toFloat();setTextColor(color)
            setPadding(0,dp(4),0,dp(4));if(bold)setTypeface(null,Typeface.BOLD)
        }
        parent.addView(view,LinearLayout.LayoutParams(-1,-2));return view
    }
    private fun screen(title:String,subtitle:String="") {
        val scroll=ScrollView(this).apply { isFillViewport=true;setBackgroundColor(surface) }
        layout=LinearLayout(this).apply {
            orientation=LinearLayout.VERTICAL;setPadding(dp(20),dp(42),dp(20),dp(28))
        }
        scroll.addView(layout);setContentView(scroll)
        val header=row(layout)
        val mark=TextView(this).apply {
            text="SB";textSize=17f;setTypeface(null,Typeface.BOLD);gravity=Gravity.CENTER
            setTextColor(paper);background=rounded(ink,15)
        }
        header.addView(mark,LinearLayout.LayoutParams(dp(46),dp(46)))
        val words=LinearLayout(this).apply {orientation=LinearLayout.VERTICAL;setPadding(dp(12),0,0,0)}
        header.addView(words,LinearLayout.LayoutParams(0,-2,1f))
        label("SecureBank",17,ink,true,words);label("Training account",12,muted,false,words)
        val gap=android.view.View(this);layout.addView(gap,LinearLayout.LayoutParams(1,dp(12)))
        label(title,29,ink,true)
        if(subtitle.isNotEmpty())label(subtitle,14,muted)
        status=TextView(this).apply{ textSize=13f;setTextColor(primary);setPadding(0,dp(5),0,dp(7));gravity=Gravity.START }
        layout.addView(status,LinearLayout.LayoutParams(-1,-2))
    }
    private fun input(hintText:String,secret:Boolean=false,numeric:Boolean=false,parent:LinearLayout=layout):EditText {
        val view=EditText(this).apply {
            hint=hintText;setSingleLine(true);setTextColor(ink);setHintTextColor(muted)
            setPadding(dp(14),dp(12),dp(14),dp(12));background=rounded(surface,12)
            inputType=if(numeric) InputType.TYPE_CLASS_NUMBER else InputType.TYPE_CLASS_TEXT
            if(secret) inputType=InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
        }
        val p=LinearLayout.LayoutParams(-1,-2);p.bottomMargin=dp(12);parent.addView(view,p);return view
    }
    private fun pinInput(parent:LinearLayout):EditText = input("Four-digit confirmation PIN",true,parent=parent).apply {
        inputType=InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_VARIATION_PASSWORD
        filters=arrayOf(android.text.InputFilter.LengthFilter(4))
    }
    private fun button(text:String,secondary:Boolean=false,parent:LinearLayout=layout,action:()->Unit) {
        val view=Button(this).apply {
            this.text=text;isAllCaps=false;textSize=15f;setTypeface(null,Typeface.BOLD)
            setTextColor(if(secondary)primary else paper);background=rounded(if(secondary)Color.rgb(229,233,247)else primary,12)
            setOnClickListener{if(!busy)action()}
        }
        val p=LinearLayout.LayoutParams(-1,dp(48));p.bottomMargin=dp(9);parent.addView(view,p)
    }
    private fun tile(parent:LinearLayout,symbol:String,title:String,subtitle:String,action:()->Unit) {
        val cell=LinearLayout(this).apply{
            orientation=LinearLayout.VERTICAL;background=rounded(paper,16);setPadding(dp(13),dp(12),dp(10),dp(12))
            isClickable=true;isFocusable=true;setOnClickListener{if(!busy)action()}
        }
        val lp=LinearLayout.LayoutParams(0,-2,1f);lp.setMargins(dp(3),dp(3),dp(3),dp(6));parent.addView(cell,lp)
        val chip=TextView(this).apply{
            text=symbol;setTextColor(primary);textSize=21f;gravity=Gravity.CENTER;setTypeface(null,Typeface.BOLD);background=rounded(Color.rgb(232,236,249),12)
        }
        cell.addView(chip,LinearLayout.LayoutParams(dp(42),dp(42)))
        label(title,16,ink,true,cell);label(subtitle,12,muted,false,cell)
    }
    private fun json(vararg pairs:Pair<String,Any>):JSONObject=JSONObject().apply { pairs.forEach{put(it.first,it.second)} }
    private fun riel(field:EditText):Long?=field.text.toString().toLongOrNull() ?: run { status.text="Enter a whole amount in Khmer riel.";null }
    private fun money(riel:Long)=NumberFormat.getIntegerInstance(Locale.US).format(riel)+" ៛"

    private fun request(path:String,body:JSONObject?=null,done:(JSONObject)->Unit) {
        if(busy)return
        busy=true;status.text="Connecting to training server…"
        val auth=token
        executor.execute {
            try {
                val connection=URL(base+path).openConnection() as HttpURLConnection
                try {
                    connection.instanceFollowRedirects=false;connection.connectTimeout=15000;connection.readTimeout=60000
                    auth?.let{connection.setRequestProperty("Authorization","Bearer "+it)}
                    if(body!=null) {
                        connection.requestMethod="POST";connection.doOutput=true;connection.setRequestProperty("Content-Type","application/json")
                        connection.outputStream.use{it.write(body.toString().toByteArray(Charsets.UTF_8))}
                    }
                    val code=connection.responseCode
                    val stream=if(code in 200..299)connection.inputStream else connection.errorStream
                    val response=JSONObject(stream?.bufferedReader()?.use{it.readText()}?:"{}")
                    runOnUiThread{
                        if(!isFinishing&&!isDestroyed){busy=false;status.text="";if(code in 200..299)done(response) else status.text=response.optString("detail","Request failed ($code)")}
                    }
                }finally{connection.disconnect()}
            }catch(e:Exception){
                runOnUiThread{if(!isFinishing&&!isDestroyed){busy=false;status.text="Cannot reach lab server. Check Docker, emulator and proxy."}}
            }
        }
    }
    private fun loginScreen(){
        token=null;screen("Welcome back","Sign in to your fictional SecureBank account.")
        val panel=card();label("Sign in",20,ink,true,panel)
        label("Account name",13,muted,true,panel);val user=input("Enter account name",parent=panel)
        label("Password",13,muted,true,panel);val password=input("Enter password",true,parent=panel)
        button("Sign in",parent=panel){request("/api/auth/login",json("username" to user.text.toString(),"password" to password.text.toString())){
            token=it.getString("token");accountId=it.getString("account_id");username=it.getString("account_name");dashboard()
        }}
        label("Local simulation · no real funds or accounts",12,muted)
    }
    private fun dashboard(){
        screen("Hello, "+username.replaceFirstChar{it.titlecase()},"Manage your simulated KHR balance")
        val balanceCard=card(color=ink,padding=20,radius=23)
        balanceCard.background=GradientDrawable(GradientDrawable.Orientation.TL_BR,intArrayOf(ink,Color.rgb(57,84,145))).apply {cornerRadius=dp(23).toFloat()}
        label("AVAILABLE BALANCE",12,mint,true,balanceCard)
        val balanceView=label("— ៛",36,paper,true,balanceCard)
        label(username,14,Color.rgb(219,227,247),false,balanceCard)
        label(accountId,14,mint,true,balanceCard)
        label("Quick actions",20,ink,true)
        val r1=row(layout)
        tile(r1,"↗","Transfer","Send riel"){transferScreen()}
        tile(r1,"↓","Virtual ATM","Cash voucher"){withdrawScreen()}
        val r2=row(layout)
        tile(r2,"≡","Activity","Account ledger"){historyScreen()}
        tile(r2,"✓","Security lab","Archived case"){evidenceScreen()}
        label("Recent activity",20,ink,true)
        val recent=card(padding=14)
        label("Loading…",14,muted,false,recent)
        button("Refresh dashboard",true){dashboard()}
        button("Sign out",true){request("/api/auth/logout",JSONObject()){loginScreen()}}
        request("/api/accounts/me"){response->
            balanceView.text=money(response.getLong("balance_riel"));recent.removeAllViews()
            val records=response.getJSONArray("history")
            if(records.length()==0)label("No activity",14,muted,false,recent)
            for(i in 0 until minOf(records.length(),3)){
                val item=records.getJSONObject(i)
                label(item.getString("kind").replace('_',' '),14,ink,true,recent)
                val delta=item.getLong("delta");label((if(delta>0)"+" else "")+money(delta),14,if(delta>0)Color.rgb(16,112,75)else muted,false,recent)
            }
        }
    }
    private fun historyScreen(){
        screen("Account activity",accountId)
        val list=card();button("Back to dashboard",true){dashboard()}
        request("/api/accounts/me"){response->
            label("Available: "+money(response.getLong("balance_riel")),20,ink,true,list)
            val records=response.getJSONArray("history")
            for(i in 0 until minOf(records.length(),50)){
                val r=records.getJSONObject(i);label(r.getString("kind").replace('_',' '),15,ink,true,list);label(money(r.getLong("delta")),14,muted,false,list)
            }
        }
    }
    private fun transferScreen(){
        screen("Send riel","Review the recipient and amount before confirming.")
        val panel=card();label("From",13,muted,true,panel);label(accountId,18,ink,true,panel)
        label("Recipient account number",13,muted,true,panel);val recipient=input("e.g. 900000102",parent=panel).apply { inputType=InputType.TYPE_CLASS_NUMBER;filters=arrayOf(android.text.InputFilter.LengthFilter(9)) }
        label("Amount (KHR)",13,muted,true,panel);val amount=input("0",numeric=true,parent=panel)
        button("Review transfer",parent=panel){
            val n=riel(amount)?:return@button
            request("/api/transfers/create",json("recipient" to recipient.text.toString(),"riel" to n)){confirmScreen(it)}
        }
        button("Back to dashboard",true){dashboard()}
    }
    private fun confirmScreen(review:JSONObject){
        screen("Review transfer","Confirm the server-recorded details.")
        val panel=card()
        label(money(review.getLong("riel")),32,ink,true,panel)
        label("From: "+review.getString("sender"),15,muted,false,panel)
        label("To: "+review.getString("recipient_name"),18,ink,true,panel)
        label("Account number: "+review.getString("recipient"),14,muted,false,panel)
        label("Reference: "+review.getString("id").take(12)+"…",12,muted,false,panel)
        val pin=pinInput(panel)
        button("Confirm transfer",parent=panel){
            request("/api/transfers/confirm",json("id" to review.getString("id"),"pin" to pin.text.toString())){dashboard()}
        }
        val training=card();label("Recipient integrity check",18,ink,true,training)
        label("Validate the displayed details against the saved review. Does not transfer funds.",14,muted,false,training)
        val result=label("",13,muted,true,training)
        button("Check review (dry run)",true,training){
            request("/api/training/review-check",json("id" to review.getString("id"),"recipient" to review.getString("recipient"),"riel" to review.getLong("riel"))){
                result.text=it.getString("result")+" · No settlement performed"
            }
        }
        button("Discard review",true){dashboard()}
    }
    private fun withdrawScreen(){
        screen("Virtual ATM","Reserve simulated riel for a one-time voucher.")
        val panel=card();label("Withdrawal amount (KHR)",13,muted,true,panel);val amount=input("0",numeric=true,parent=panel)
        val pin=pinInput(panel)
        button("Reserve riel",parent=panel){val n=riel(amount)?:return@button;request("/api/withdrawals/create",json("riel" to n,"pin" to pin.text.toString())){voucherScreen(it)}}
        button("Cancel an unused voucher",true){cancelScreen("")}
        button("Back to dashboard",true){dashboard()}
    }
    private fun cancelScreen(id:String){
        screen("Cancel reservation")
        val panel=card();val reference=input("Withdrawal reference",parent=panel);reference.setText(id);val pin=pinInput(panel)
        button("Return reserved riel",parent=panel){request("/api/withdrawals/cancel",json("id" to reference.text.toString(),"pin" to pin.text.toString())){dashboard()}}
        button("Back",true){dashboard()}
    }
    private fun voucherScreen(voucher:JSONObject){
        screen("Voucher created","Redeem once at the virtual ATM. Expires in 10 minutes.")
        val panel=card();label(money(voucher.getLong("riel")),32,ink,true,panel)
        val code=label(voucher.getString("code"),17,primary,true,panel);code.setTextIsSelectable(true)
        label("Reference: "+voucher.getString("id"),12,muted,false,panel)
        button("Copy voucher",parent=panel){
            val clipboard=getSystemService(CLIPBOARD_SERVICE) as android.content.ClipboardManager
            clipboard.setPrimaryClip(android.content.ClipData.newPlainText("Training voucher",voucher.getString("code")));status.text="Copied."
        }
        button("Cancel reservation",true){cancelScreen(voucher.getString("id"))}
        button("Done",true){dashboard()}
    }
    private fun evidenceScreen(){
        screen("Archived incident","Synthetic evidence, separate from the active ledger.")
        val panel=card();val output=label("",14,ink,false,panel);output.setTextIsSelectable(true)
        button("Back to dashboard",true){dashboard()}
        request("/api/evidence"){output.text=it.toString(2)}
    }
}
