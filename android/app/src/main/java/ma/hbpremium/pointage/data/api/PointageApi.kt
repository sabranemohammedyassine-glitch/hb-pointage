package ma.hbpremium.pointage.data.api

import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Query

/** Endpoints used by the employee app (SDD §6.2). Paths are relative to API_BASE_URL. */
interface PointageApi {
    @POST("auth/mobile/login")
    suspend fun login(
        @Body body: MobileLoginRequest,
    ): TokenResponse

    @POST("auth/refresh")
    suspend fun refresh(
        @Body body: RefreshRequest,
    ): TokenResponse

    @POST("auth/logout")
    suspend fun logout(
        @Body body: RefreshRequest,
    )

    @GET("me/today")
    suspend fun today(): TodayResponse

    @GET("me/schedule")
    suspend fun schedule(
        @Query("from") from: String,
        @Query("to") to: String,
    ): List<PlannedDay>

    @GET("me/punches")
    suspend fun history(
        @Query("days") days: Int = 7,
    ): List<HistoryPunch>

    @GET("me/context-cache")
    suspend fun contextCache(
        @Query("days") days: Int = 7,
    ): ContextCache

    @POST("me/consent")
    suspend fun consent(): ConsentResponse

    @POST("punches")
    suspend fun punch(
        @Body body: PunchRequest,
    ): PunchResponse

    @POST("punches/sync")
    suspend fun sync(
        @Body body: SyncRequest,
    ): SyncResponse
}
